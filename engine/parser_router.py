import os
import re
import logging
from .extractor import Extractor
from database.models import load_extraction_rules, load_unit_dict, load_synonym_dict
from .normalizer import Normalizer
from utils.queue_handler import QueueHandler, MessageType
from config import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


PARSER_MAP = {
    ".pdf": Extractor.extract_pdf,
    ".docx": Extractor.extract_docx,
    ".doc": Extractor.extract_docx,
    ".xlsx": Extractor.extract_excel,
    ".xls": Extractor.extract_excel,
}


def resolve_parser(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    return PARSER_MAP.get(ext)


def _extract_fields(text, rules, normalizer, queue_handler=None):
    extracted = {}
    for rule in rules:
        try:
            pattern = re.compile(rule["regex"])
        except re.error as e:
            logger.warning("提取规则 [%s] 正则无效，已跳过: %s", rule.get("field_name"), e)
            continue
        match = pattern.search(text)
        if match:
            # 有捕获组取组1, 无捕获组取整段匹配
            value = (match.group(1) if match.groups() else match.group(0)).strip()
            value = normalizer.full_normalize(value)
            extracted[rule["field_name"]] = value
            if queue_handler:
                queue_handler.put(MessageType.PROGRESS, ("Extract", f"  提取 [{rule['field_name']}] = {value}"))
    return extracted


def parse_document(file_path, slot=None, queue_handler=None):
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型: {ext}")

    if queue_handler:
        queue_handler.put(MessageType.PROGRESS, ("Parse", f"正在解析: {os.path.basename(file_path)}"))

    rules = load_extraction_rules(slot=slot)
    normalizer = Normalizer(unit_dict=load_unit_dict(), synonym_dict=load_synonym_dict())

    if ext == ".pdf":
        pages = Extractor.extract_pdf(file_path)
        full_text = "\n".join(p["text"] for p in pages)
        rich_text = "\n".join(p["rich_text"] for p in pages)
        tables = Extractor.extract_table_from_pdf(file_path)

        result = {"raw_text": full_text, "rich_text": rich_text, "pages": pages, "tables": tables}
        result["extracted"] = _extract_fields(full_text, rules, normalizer, queue_handler)
        return result

    elif ext in (".docx", ".doc"):
        data = Extractor.extract_docx(file_path)
        full_text = "\n".join(p["text"] for p in data["paragraphs"])
        tables = data["tables"]

        result = {"raw_text": full_text, "paragraphs": data["paragraphs"], "tables": tables}
        result["extracted"] = _extract_fields(full_text, rules, normalizer, queue_handler)
        return result

    elif ext in (".xlsx", ".xls"):
        sheets = Extractor.extract_excel(file_path)
        all_text = "\n".join(
            "\n".join("\t".join(row) for row in rows)
            for rows in sheets.values()
        )

        result = {"raw_text": all_text, "sheets": sheets}
        result["extracted"] = _extract_fields(all_text, rules, normalizer, queue_handler)
        return result

    return None
