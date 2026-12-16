"""Extract publisher text without synthesizing abilities or hardware estimates."""
import json
import re


def as_list(value):
    if isinstance(value, str):
        return [value]
    return value if isinstance(value, list) else []


def section(markdown, headings):
    for match in re.finditer(r"^(#{1,6})[ \t]+(.+)$", markdown, re.M):
        label = match[2].strip(" *:#").lower()
        if label in headings:
            rest = markdown[match.end():]
            return re.split(r"^#{1," + str(len(match[1])) + r"}\s+", rest, 1, flags=re.M)[0].strip()
    return ""


def hardware_table(markdown, filename):
    """Keep units and column names with the selected quantization's row."""
    if filename:
        lines = markdown.splitlines()
        for index, line in enumerate(lines):
            if "|" in line and re.search(r"\b(?:RAM|VRAM|memory)\b", line, re.I):
                for row in lines[index + 2:]:
                    if "|" not in row:
                        break
                    if filename in row:
                        return "\n".join((line, lines[index + 1], row))
    return ""


def extract(markdown, card, filename=""):
    body = re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", markdown.replace("\r\n", "\n"),
                  count=1, flags=re.S).strip()
    description = (card.get("description") or section(body, {
        "description", "model description", "overview", "model overview", "about the model"}))
    if not description:
        # The first prose paragraph often follows a title, badges and links.
        for paragraph in re.split(r"\n\s*\n", re.sub(r"^#.+$", "", body, flags=re.M)):
            text = paragraph.strip()
            if text and not text.startswith(("!", "[!", "<", "|", "```", "---", ">")):
                description = text
                break
    if isinstance(description, str):
        description = description.split("<!-- description end -->", 1)[0].strip()
    strengths = as_list(card.get("strengths")) + as_list(card.get("capabilities"))
    block = section(body, {"strengths", "model strengths", "capabilities", "key capabilities",
                           "key strengths", "key features", "features"})
    if block:
        strengths.extend(re.sub(r"^(?:[-*+]|\d+\.)\s+", "", line.strip())
                         for line in block.splitlines() if line.strip())
    requirements = next((card[k] for k in ("run_requirements", "hardware_requirements",
                         "system_requirements", "requirements", "hardware") if card.get(k)), "")
    if not requirements:
        requirements = section(body, {"hardware", "system requirements", "hardware requirements",
                                      "minimum hardware requirements", "memory requirements",
                                      "run requirements", "recommended hardware", "requirements",
                                      "hardware and software", "inference requirements"})
    table = hardware_table(body, filename)
    details = {}
    if table:
        headings, _, values = table.splitlines()
        names = [name.strip().lower() for name in headings.strip(" |").split("|")]
        details = dict(zip(names, (v.strip() for v in values.strip(" |").split("|"))))
        if details.get("use case"):
            strengths.append(details["use case"])
    if not requirements:
        requirements = table
    if not requirements:
        requirements = "\n".join(line.strip() for line in body.splitlines()
                                 if "|" not in line and re.search(
                                     r"(?:\d+\s*(?:Gi?B|Mi?B)\s+(?:of\s+)?(?:V?RAM|memory)|"
                                     r"\bV?RAM\b.{0,40}\d+\s*(?:Gi?B|Mi?B))", line, re.I))
    if not isinstance(requirements, str):
        requirements = json.dumps(requirements, ensure_ascii=False, indent=2)
    return {"description": description, "strengths": strengths,
            "run-requirements": requirements, "size": details.get("size")}
