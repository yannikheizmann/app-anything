import json
import sys

from app_anything.checks.report import Report
from app_anything.checks.reporters.base import reporter
from app_anything.checks.rule import Status

_STATUS_ICONS = {
    Status.PASS: "PASS",
    Status.FAIL: "FAIL",
    Status.SKIPPED: "skip",
    Status.INTERNAL: "!!",
}


def _color(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stderr.isatty() else text


@reporter("text")
class TextReporter:
    def render(self, report: Report) -> str:
        lines = [
            f"app-anything check — {report.project.manifest.id} {report.project.manifest.version}",
            "",
        ]
        for result in report.results:
            icon = _STATUS_ICONS[result.status]
            severity = result.meta.severity.value
            line = f"{icon:<5} {result.meta.id} {result.meta.title} [{severity}]"
            if result.status is Status.FAIL:
                line = _color(line, "31")
            elif result.status is Status.INTERNAL:
                line = _color(line, "33")
            lines.append(line)
            if result.status is Status.SKIPPED and result.detail:
                lines.append(f"        {result.detail}")
            if result.status is Status.INTERNAL:
                lines.append(f"        internal error: {result.detail.splitlines()[-1]}")
            for finding in result.findings:
                where = finding.location.render() if finding.location else "-"
                lines.append(f"        {where}: {finding.message}")
                if finding.fix:
                    lines.append(f"        fix: {finding.fix}")
        counts = report.counts()
        lines.append("")
        summary = (
            f"{counts['pass']} passed, {counts['fail']} failed, "
            f"{counts['skipped']} skipped, {counts['internal']} internal"
        )
        lines.append(_color(summary, "31") if report.failed() else _color(summary, "32"))
        return "\n".join(lines) + "\n"


@reporter("json")
class JsonReporter:
    def render(self, report: Report) -> str:
        return json.dumps(report.to_document(), sort_keys=True, indent=2) + "\n"


@reporter("markdown")
class MarkdownReporter:
    def render(self, report: Report) -> str:
        lines = [
            f"## app-anything check — {report.project.manifest.id} {report.project.manifest.version}",
            "",
            "| Rule | Status | Findings |",
            "|---|---|---|",
        ]
        for result in report.results:
            findings = "<br>".join(
                f"{finding.location.render() if finding.location else '-'}: {finding.message}"
                for finding in result.findings
            )
            lines.append(f"| {result.meta.id} {result.meta.title} | {result.status.value} | {findings} |")
        counts = report.counts()
        lines.append("")
        lines.append(f"**{counts['pass']} passed, {counts['fail']} failed, {counts['skipped']} skipped**")
        return "\n".join(lines) + "\n"


@reporter("sarif")
class SarifReporter:
    def render(self, report: Report) -> str:
        results = []
        for result in report.results:
            for finding in result.findings:
                results.append(
                    {
                        "ruleId": str(finding.rule),
                        "level": "error" if finding.severity.value == "error" else "warning",
                        "message": {"text": finding.message},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {
                                        "uri": finding.location.file if finding.location else report.project.root.name
                                    }
                                }
                            }
                        ],
                    }
                )
        document = {
            "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "app-anything",
                            "informationUri": "https://app-anything.dev",
                        }
                    },
                    "results": results,
                }
            ],
        }
        return json.dumps(document, sort_keys=True, indent=2) + "\n"


__all__ = ["JsonReporter", "MarkdownReporter", "SarifReporter", "TextReporter"]
