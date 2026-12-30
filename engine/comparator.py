import re
from datetime import datetime
from .normalizer import Normalizer
from database.models import load_comparison_rules
from utils.queue_handler import MessageType


OPERATOR_MAP = {}


def register_op(name):
    def wrapper(fn):
        OPERATOR_MAP[name] = fn
        return fn
    return wrapper


@register_op("EQ")
def op_eq(bid_val, resp_val):
    if bid_val is None or resp_val is None:
        return None
    return str(bid_val).strip() == str(resp_val).strip()


@register_op("NE")
def op_ne(bid_val, resp_val):
    if bid_val is None or resp_val is None:
        return None
    return str(bid_val).strip() != str(resp_val).strip()


def _numeric_pair(bid_val, resp_val):
    """Return (bid, resp) floats for comparison, or None when not comparable.

    Values are compared together with their units. When two values carry
    different units that belong to the same conversion family (e.g. 年 vs 月,
    万元 vs 元) they are converted to a common base before comparing. Units
    from different families are not like-for-like, so None is returned to
    force an indeterminate (skip) result instead of a silently wrong
    pass/fail.
    """
    from engine import unit_convert
    b, bu = Normalizer.extract_comparable(bid_val)
    r, ru = Normalizer.extract_comparable(resp_val)
    if b is None or r is None:
        return None
    if bu == ru:
        return b, r
    if bu and ru and unit_convert.same_family(bu, ru):
        return unit_convert.to_base(b, bu)[0], unit_convert.to_base(r, ru)[0]
    # different (or unknown-mismatched) units -> not comparable
    return None


@register_op("GTE")
def op_gte(bid_val, resp_val):
    pair = _numeric_pair(bid_val, resp_val)
    if pair is None:
        return None
    b, r = pair
    return r >= b


@register_op("LTE")
def op_lte(bid_val, resp_val):
    pair = _numeric_pair(bid_val, resp_val)
    if pair is None:
        return None
    b, r = pair
    return r <= b


@register_op("GT")
def op_gt(bid_val, resp_val):
    pair = _numeric_pair(bid_val, resp_val)
    if pair is None:
        return None
    b, r = pair
    return r > b


@register_op("LT")
def op_lt(bid_val, resp_val):
    pair = _numeric_pair(bid_val, resp_val)
    if pair is None:
        return None
    b, r = pair
    return r < b


@register_op("CONTAINS")
def op_contains(bid_val, resp_val):
    if bid_val is None or resp_val is None:
        return None
    return str(bid_val).strip() in str(resp_val).strip()


@register_op("NOT_CONTAINS")
def op_not_contains(bid_val, resp_val):
    if bid_val is None or resp_val is None:
        return None
    return str(bid_val).strip() not in str(resp_val).strip()


@register_op("REGEX")
def op_regex(bid_val, resp_val):
    if bid_val is None or resp_val is None:
        return None
    try:
        return bool(re.search(str(resp_val), str(bid_val)))
    except re.error:
        return None


class Comparator:
    def __init__(self, queue_handler=None):
        self.queue_handler = queue_handler

    def compare(self, bid_data, resp_data_by_slot):
        rules = load_comparison_rules()
        results = []

        for rule in rules:
            try:
                result = self._evaluate_rule(rule, bid_data, resp_data_by_slot)
                results.append(result)
                if self.queue_handler:
                    self.queue_handler.put(MessageType.PROGRESS, ("Compare", f"比对规则 [{rule['rule_name']}]: {result['status']}"))
            except Exception as e:
                results.append({
                    "rule_id": rule["id"],
                    "rule_name": rule["rule_name"],
                    "status": "error",
                    "risk_level": rule["risk_level"],
                    "error_message": rule["error_message"],
                    "detail": str(e),
                })

        return results

    def _evaluate_rule(self, rule, bid_data, resp_data_by_slot):
        field_bid = rule.get("field_bid")
        field_resp = rule.get("field_response")
        operator = rule.get("operator")
        error_msg = rule.get("error_message")
        risk_level = rule.get("risk_level")
        cross_validate = rule.get("cross_validate", 0)
        cross_slot = rule.get("cross_slot")
        cross_field = rule.get("cross_field")

        # Resolve response value: search across all response slots
        resp_val = None
        for slot_name, data in resp_data_by_slot.items():
            extracted = data.get("extracted", {})
            if field_resp in extracted:
                resp_val = extracted[field_resp]
                break

        # Resolve bid / reference value
        bid_val = None

        if cross_validate and cross_slot and cross_field:
            # Cross-document: look up the reference field from another slot
            if cross_slot == "招标文件" and bid_data:
                extracted = bid_data.get("extracted", {})
                if cross_field in extracted:
                    bid_val = extracted[cross_field]
                elif self.queue_handler:
                    self.queue_handler.put(MessageType.PROGRESS,
                        ("Compare", f"  跨文档: {cross_slot}.{cross_field} 未提取到"))
            elif cross_slot in resp_data_by_slot:
                extracted = resp_data_by_slot[cross_slot].get("extracted", {})
                if cross_field in extracted:
                    bid_val = extracted[cross_field]
                elif self.queue_handler:
                    self.queue_handler.put(MessageType.PROGRESS,
                        ("Compare", f"  跨文档: {cross_slot}.{cross_field} 未提取到"))
            # Also try field_bid as fallback
            if bid_val is None and field_bid and bid_data:
                extracted = bid_data.get("extracted", {})
                if field_bid in extracted:
                    bid_val = extracted[field_bid]
        elif field_bid and bid_data:
            extracted = bid_data.get("extracted", {})
            if field_bid in extracted:
                bid_val = extracted[field_bid]

        op_fn = OPERATOR_MAP.get(operator)
        if not op_fn:
            return self._make_result(rule, "error", risk_level, error_msg,
                                     f"未知操作符: {operator}")

        passed = op_fn(bid_val, resp_val)

        if passed is None:
            return self._make_result(rule, "skip", "无法判定", error_msg,
                                     "缺失比对数据，无法判定，未参与合规结论")
        if passed:
            return self._make_result(rule, "pass", "合规", error_msg,
                                     "比对通过")
        else:
            from database.models import load_rejection_tags
            tags = load_rejection_tags()
            matched_tags = []
            # 标签为短语/词, 直接子串匹配; 空标签与空白标签忽略
            for tag in tags:
                t = (tag or "").strip()
                if not t:
                    continue
                for slot_data in resp_data_by_slot.values():
                    raw_text = slot_data.get("raw_text", "")
                    if t in raw_text:
                        matched_tags.append(t)
                        break
            return self._make_result(rule, "fail", risk_level, error_msg,
                                     f"值不匹配: bid={bid_val}, resp={resp_val}",
                                     matched_tags)

    def _make_result(self, rule, status, risk_level, error_message, detail, tags=None):
        return {
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "status": status,
            "risk_level": risk_level,
            "error_message": error_message,
            "detail": detail,
            "matched_tags": tags or [],
        }
