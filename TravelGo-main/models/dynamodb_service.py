"""Reusable DynamoDB service layer for TravelGo models."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import re
import uuid
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError, BotoCoreError
from boto3.dynamodb.conditions import Attr


ISO_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
DATETIME_FIELDS = {
    "created_at",
    "updated_at",
    "booking_date",
    "timestamp",
    "expires_at",
    "expiry_time",
}


class DynamoDBService:
    """Centralized DynamoDB data access service using a single-table layout."""

    def __init__(self, access_key: str, secret_key: str, region: str, table_name: str):
        self._resource = boto3.resource(
            "dynamodb",
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        # Reusable table reference used by all model operations.
        self._table = self._resource.Table(table_name)

    @staticmethod
    def new_id() -> str:
        """Generate a unique string ID compatible with existing route usage."""
        return uuid.uuid4().hex

    def insert(self, entity_type: str, document: Dict[str, Any], item_id: Optional[str] = None) -> Dict[str, Any]:
        """Insert one document (Mongo insert_one equivalent)."""
        now = datetime.now(timezone.utc)
        doc = dict(document)
        doc.setdefault("_id", item_id or self.new_id())
        doc.setdefault("created_at", now)
        doc.setdefault("updated_at", now)
        item = self._to_storage(doc, entity_type)
        try:
            self._table.put_item(Item=item)
            return doc
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"DynamoDB insert failed for {entity_type}: {exc}") from exc

    def find_one(self, entity_type: str, filters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find one document by exact/conditional filters."""
        items = self.find_many(entity_type, filters=filters, limit=1)
        return items[0] if items else None

    def find_many(
        self,
        entity_type: str,
        filters: Optional[Dict[str, Any]] = None,
        sort_by: Optional[str] = None,
        sort_order: int = 1,
        skip: int = 0,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Find many documents (Mongo find/query/scan equivalent)."""
        try:
            # Scan by entity_type and then filter in Python to keep model logic simple.
            payload = self._table.scan(FilterExpression=Attr("entity_type").eq(entity_type))
            items = payload.get("Items", [])
            while "LastEvaluatedKey" in payload:
                payload = self._table.scan(
                    FilterExpression=Attr("entity_type").eq(entity_type),
                    ExclusiveStartKey=payload["LastEvaluatedKey"],
                )
                items.extend(payload.get("Items", []))
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"DynamoDB scan failed for {entity_type}: {exc}") from exc

        docs = [self._from_storage(i) for i in items]
        if filters:
            docs = [d for d in docs if self._match_filter(d, filters)]
        if sort_by:
            docs.sort(key=lambda x: x.get(sort_by), reverse=(sort_order == -1))
        if skip:
            docs = docs[skip:]
        if limit is not None:
            docs = docs[:limit]
        return docs

    def count(self, entity_type: str, filters: Optional[Dict[str, Any]] = None) -> int:
        """Count documents (Mongo count_documents equivalent)."""
        return len(self.find_many(entity_type, filters=filters))

    def update_first(
        self,
        entity_type: str,
        filters: Dict[str, Any],
        set_values: Optional[Dict[str, Any]] = None,
        inc_values: Optional[Dict[str, Any]] = None,
        push_values: Optional[Dict[str, Any]] = None,
        upsert: bool = False,
        set_on_insert: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update first matched document (Mongo update_one equivalent)."""
        doc = self.find_one(entity_type, filters)
        if not doc and not upsert:
            return None
        if not doc:
            doc = dict(filters)
            if set_on_insert:
                doc.update(set_on_insert)
            doc = self.insert(entity_type, doc)

        self._apply_mutations(doc, set_values, inc_values, push_values)
        doc["updated_at"] = datetime.now(timezone.utc)
        self._put_existing(entity_type, doc)
        return doc

    def update_many(
        self,
        entity_type: str,
        filters: Dict[str, Any],
        set_values: Optional[Dict[str, Any]] = None,
        inc_values: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Update all matched documents (Mongo update_many equivalent)."""
        docs = self.find_many(entity_type, filters=filters)
        for doc in docs:
            self._apply_mutations(doc, set_values, inc_values, None)
            doc["updated_at"] = datetime.now(timezone.utc)
            self._put_existing(entity_type, doc)
        return len(docs)

    def delete_first(self, entity_type: str, filters: Dict[str, Any]) -> bool:
        """Delete first matched document (Mongo delete_one equivalent)."""
        doc = self.find_one(entity_type, filters)
        if not doc:
            return False
        self._delete_by_id(entity_type, doc["_id"])
        return True

    def delete_many(self, entity_type: str, filters: Dict[str, Any]) -> int:
        """Delete all matched documents (Mongo delete_many equivalent)."""
        docs = self.find_many(entity_type, filters=filters)
        for doc in docs:
            self._delete_by_id(entity_type, doc["_id"])
        return len(docs)

    def replace(self, entity_type: str, doc: Dict[str, Any]) -> Dict[str, Any]:
        """Replace existing document by ID."""
        self._put_existing(entity_type, doc)
        return doc

    def _apply_mutations(self, doc: Dict[str, Any], set_values, inc_values, push_values) -> None:
        if set_values:
            doc.update(set_values)
        if inc_values:
            for k, v in inc_values.items():
                doc[k] = (doc.get(k, 0) or 0) + v
        if push_values:
            for key, value in push_values.items():
                existing = doc.get(key, [])
                if not isinstance(existing, list):
                    existing = []
                if isinstance(value, dict) and "$each" in value:
                    existing.extend(value.get("$each", []))
                    if "$slice" in value:
                        slice_value = int(value["$slice"])
                        if slice_value < 0:
                            existing = existing[slice_value:]
                        else:
                            existing = existing[:slice_value]
                else:
                    existing.append(value)
                doc[key] = existing

    def _put_existing(self, entity_type: str, doc: Dict[str, Any]) -> None:
        item = self._to_storage(doc, entity_type)
        try:
            self._table.put_item(Item=item)
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"DynamoDB update failed for {entity_type}: {exc}") from exc

    def _delete_by_id(self, entity_type: str, item_id: str) -> None:
        try:
            self._table.delete_item(Key={"pk": f"{entity_type}#{item_id}", "sk": "META"})
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"DynamoDB delete failed for {entity_type}: {exc}") from exc

    def _to_storage(self, doc: Dict[str, Any], entity_type: str) -> Dict[str, Any]:
        item_id = str(doc.get("_id") or self.new_id())
        payload = {
            "pk": f"{entity_type}#{item_id}",
            "sk": "META",
            "entity_type": entity_type,
            "_id": item_id,
        }
        for k, v in doc.items():
            if k in {"pk", "sk", "entity_type"}:
                continue
            payload[k] = self._serialize(v)
        return payload

    def _from_storage(self, item: Dict[str, Any]) -> Dict[str, Any]:
        doc = {}
        for k, v in item.items():
            if k in {"pk", "sk", "entity_type"}:
                continue
            doc[k] = self._deserialize(v, field_name=k)
        return doc

    def _serialize(self, value: Any) -> Any:
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc).isoformat()
        if isinstance(value, float):
            return Decimal(str(value))
        if isinstance(value, dict):
            return {k: self._serialize(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._serialize(v) for v in value]
        return value

    def _deserialize(self, value: Any, field_name: Optional[str] = None) -> Any:
        if isinstance(value, Decimal):
            if value % 1 == 0:
                return int(value)
            return float(value)
        if isinstance(value, dict):
            return {k: self._deserialize(v, field_name=k) for k, v in value.items()}
        if isinstance(value, list):
            return [self._deserialize(v) for v in value]
        if isinstance(value, str) and field_name in DATETIME_FIELDS and ISO_Z_RE.match(value):
            try:
                normalized = value.replace("Z", "+00:00")
                return datetime.fromisoformat(normalized)
            except ValueError:
                return value
        return value

    def _match_filter(self, doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
        for key, expected in query.items():
            if key == "$or":
                if not any(self._match_filter(doc, sub) for sub in expected):
                    return False
                continue
            if key == "$expr":
                if "$lt" in expected:
                    left, right = expected["$lt"]
                    left_value = self._resolve_expr_operand(doc, left)
                    right_value = self._resolve_expr_operand(doc, right)
                    if not (left_value < right_value):
                        return False
                continue

            actual = doc.get(key)
            if isinstance(expected, dict):
                if "$regex" in expected:
                    pattern = expected.get("$regex", "")
                    flags = re.IGNORECASE if expected.get("$options") == "i" else 0
                    if not isinstance(actual, str) or re.search(pattern, actual, flags) is None:
                        return False
                if "$gte" in expected and not (actual is not None and actual >= expected["$gte"]):
                    return False
                if "$lte" in expected and not (actual is not None and actual <= expected["$lte"]):
                    return False
                if "$gt" in expected and not (actual is not None and actual > expected["$gt"]):
                    return False
                if "$lt" in expected and not (actual is not None and actual < expected["$lt"]):
                    return False
                if "$in" in expected:
                    if isinstance(actual, list):
                        if not any(v in actual for v in expected["$in"]):
                            return False
                    elif actual not in expected["$in"]:
                        return False
                if "$ne" in expected and actual == expected["$ne"]:
                    return False
            else:
                if actual != expected:
                    return False
        return True

    @staticmethod
    def _resolve_expr_operand(doc: Dict[str, Any], operand: Any) -> Any:
        if isinstance(operand, str) and operand.startswith("$"):
            return doc.get(operand[1:])
        return operand
