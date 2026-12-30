import re
from datetime import datetime


class Normalizer:
    def __init__(self, unit_dict=None, synonym_dict=None):
        self.unit_dict = unit_dict or {}
        self.synonym_dict = synonym_dict or {}

    def clean_unit(self, text):
        if not text:
            return text
        result = str(text)
        for raw, clean in self.unit_dict.items():
            result = re.sub(re.escape(raw), clean, result, flags=re.IGNORECASE)
        return result

    def normalize_synonym(self, text):
        if not text:
            return text
        result = str(text)
        for raw, norm in self.synonym_dict.items():
            result = re.sub(re.escape(raw), norm, result, flags=re.IGNORECASE)
        return result

    def full_normalize(self, text):
        return self.normalize_synonym(self.clean_unit(text))

    @staticmethod
    def extract_number(text):
        if not text:
            return None
        match = re.search(r"([\d,]+(?:\.\d+)?)", str(text))
        if match:
            return float(match.group(1).replace(",", ""))
        return None

    @staticmethod
    def extract_number_with_unit(text):
        if not text:
            return None, None
        match = re.search(r"([\d,]+(?:\.\d+)?)\s*(\D+)", str(text))
        if match:
            num = float(match.group(1).replace(",", ""))
            unit = match.group(2).strip()
            return num, unit
        return None, None

    @staticmethod
    def extract_comparable(text):
        """Return (value, unit) for numeric comparison.

        value: float or None. unit: normalized unit string, or None when the
        value is a bare number with no unit. Used by the numeric operators so
        that a quantity and its unit are compared together; when two values
        carry different non-empty units the caller must treat the comparison
        as indeterminate rather than comparing the bare magnitudes.
        """
        if text is None:
            return None, None
        s = str(text).strip()
        if not s:
            return None, None
        # 去掉数量词修饰 (不超过/不少于/约/约等), 只保留数值与单位
        m = re.search(r"\d", s)
        if not m:
            return None, None
        tail = s[m.start():]
        match = re.match(r"([\d,]+(?:\.\d+)?)\s*(\D*)", tail)
        if match:
            num = float(match.group(1).replace(",", ""))
            unit = match.group(2).strip()
            return num, (unit if unit else None)
        return None, None

    @staticmethod
    def cast_value(value, data_type):
        if value is None:
            return None
        if data_type == "number":
            try:
                return float(str(value).replace(",", "").replace("¥", "").replace("￥", ""))
            except (ValueError, TypeError):
                return None
        if data_type == "date":
            s = str(value).strip()
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M"):
                try:
                    return datetime.strptime(s, fmt)
                except ValueError:
                    continue
            return s  # 无法解析时退回原始文本, 由调用方决定
        return str(value).strip()
