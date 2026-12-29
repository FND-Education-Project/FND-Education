#!/usr/bin/env python3
"""
Prepare canonical repository content for the Jekyll website.

Canonical Markdown remains optimized for GitHub and is never edited here.
This script creates a generated website copy under web/, adds Jekyll front
matter, removes repository-only navigation, translates public links, and copies
approved public assets.

Publication is allowlist-based. In particular, reference/_internal/ is a
permanent repository-only area and is never published.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"

HOME_SOURCE = ROOT / "README.md"
COURSE_ROOT = ROOT / "course"
REFERENCE_ROOT = ROOT / "reference"
INTERNAL_REFERENCE_ROOT = REFERENCE_ROOT / "_internal"
GLOSSARY_SOURCE = ROOT / "glossary" / "README.md"
BOOKLETS_SOURCE = ROOT / "booklets" / "README.md"
PUZZLES_SOURCE = ROOT / "assets" / "puzzles" / "README.md"
CONTACT_SOURCE = ROOT / "contact" / "README.md"
ADDITIONAL_INFO_SOURCE = (
    ROOT / "docs" / "project" / "additional-project-information.md"
)
HUMAN_SITEMAP_SOURCE = ROOT / "SITEMAP.md"
GLOSSARY_TYPE_MAP = INTERNAL_REFERENCE_ROOT / "schema" / "glossary-type-map.json"
PAGE_SCHEMA_POLICY = INTERNAL_REFERENCE_ROOT / "schema" / "page-schema-policy.json"

GITHUB_BLOB_BASE = (
    "https://github.com/FND-Education-Project/FND-Education/blob/main/"
)

NAV_BLOCKS = ("BREADCRUMB",)

PART_RE = re.compile(r"^part-(\d+)-", re.IGNORECASE)
MODULE_RE = re.compile(r"^module-(\d+)-", re.IGNORECASE)
LESSON_RE = re.compile(r"^(\d+)-.+\.md$", re.IGNORECASE)
# Display positions are independent of durable original routes and account keys.
# New content uses reserved numeric slots 24–28 plus a separate URL namespace;
# no original m6–m10 identity is ever assigned to a new lesson.
# Source order and visible module numbering are identical: 01–19.
# Previous edition paths are removed; public lessons use /course/mN/page/.
EXPECTED_MODULES = 19
EXPECTED_LESSONS = 59

NUMBERED_MD_RE = re.compile(r"^(\d+)-(.+)\.md$", re.IGNORECASE)


@dataclass(frozen=True)
class CoursePage:
    source: Path
    kind: str
    part_number: int | None = None
    module_number: int | None = None
    lesson_number: int | None = None

    @property
    def is_core(self) -> bool:
        return True

    @property
    def display_module_number(self) -> int | None:
        return self.module_number

    @property
    def display_part_number(self) -> int | None:
        return self.part_number

    @property
    def progress_eligible(self) -> bool:
        return self.kind == "lesson"

    @property
    def module_url(self) -> str:
        return f"/course/m{self.module_number}/"

    @property
    def public_url(self) -> str:
        if self.kind == "course":
            return "/course/"
        if self.kind == "module":
            return self.module_url
        return f"{self.module_url}{self.lesson_number}/"

    @property
    def destination(self) -> Path:
        """Mirror the public route without deriving it from display labels."""
        return WEB / self.public_url.strip("/") / "index.md"

    @property
    def jekyll_path(self) -> str:
        return self.destination.relative_to(WEB).as_posix()

    @property
    def layout(self) -> str:
        return "landing" if self.kind in {"course", "module"} else "course"


@dataclass(frozen=True)
class ReferencePage:
    source: Path
    kind: str
    public_url: str
    section: str | None = None
    symptom_slug: str | None = None
    number: int | None = None

    @property
    def destination(self) -> Path:
        relative = self.public_url.strip("/")
        if not relative:
            raise ValueError("Reference public URL cannot be the site root")
        return WEB / relative / "index.md"

    @property
    def jekyll_path(self) -> str:
        return self.destination.relative_to(WEB).as_posix()

    @property
    def layout(self) -> str:
        if self.kind in {"diagnostic-technique", "recovery-technique"}:
            return "technique"
        return "reference"


@dataclass(frozen=True)
class NavigationLinks:
    previous_url: str | None
    previous_title: str | None
    next_url: str | None
    next_title: str | None


def yaml_string(value: str) -> str:
    """Return a double-quoted YAML-safe scalar using JSON escaping."""
    return json.dumps(value, ensure_ascii=False)


def reference_folder_slug(folder_name: str) -> str:
    """Map canonical Reference folder names to their public symptom slug."""
    aliases = {
        "functional_tics": "functional-tics-and-tic-like-symptoms",
    }
    return aliases.get(
        folder_name,
        folder_name.replace("_", "-"),
    )


def humanize_slug(slug: str) -> str:
    """Create a readable breadcrumb label from a stable URL slug."""
    special = {
        "fnd": "FND",
        "fcd": "FCD",
        "pppd": "PPPD",
    }
    return " ".join(
        special.get(word.lower(), word.capitalize())
        for word in slug.split("-")
    )


def remove_nav_blocks(text: str) -> str:
    """Remove repository-only breadcrumb blocks from the website copy."""
    for name in NAV_BLOCKS:
        pattern = re.compile(
            rf"\\?<!--\s*NAV-{name}:START\s*-->.*?"
            rf"<!--\s*NAV-{name}:END\s*-->\s*",
            re.IGNORECASE | re.DOTALL,
        )
        text = pattern.sub("", text)
    return text


def remove_plain_reference_breadcrumb(text: str) -> str:
    """
    Remove the older one-line breadcrumb form used on some Reference pages.

    It is intentionally limited to a line beginning with [Home] near the top
    and containing the Reference Library link.
    """
    top = text[:2500]
    match = re.search(
        r"^\[Home\]\([^)]+\).*?\[Reference Library\]\([^)]+\).*?$",
        top,
        re.MULTILINE,
    )
    if not match:
        return text
    return text[: match.start()] + text[match.end() :].lstrip("\n")


def remove_context_navigation(text: str) -> str:
    """Remove repository-only NAV-CONTEXT blocks from the website copy."""
    pattern = re.compile(
        r"\\?<!--\s*NAV-CONTEXT:START\s*-->.*?"
        r"<!--\s*NAV-CONTEXT:END\s*-->\s*",
        re.IGNORECASE | re.DOTALL,
    )
    return pattern.sub("", text)


def normalize_generated_horizontal_rules(text: str) -> str:
    """
    Normalize standalone thematic breaks in the generated website copy.

    A line containing only *** is Markdown's horizontal-rule syntax, not
    strong/italic text. Converting that exact standalone form to --- avoids
    Kramdown edge cases after <br>-based navigation menus. Adjacent thematic
    rules are then collapsed so audience menus never render double rules.
    Inline *** emphasis is untouched.
    """
    text = re.sub(
        r"^[ \t]*\*\*\*[ \t]*$",
        "---",
        text,
        flags=re.MULTILINE,
    )

    return re.sub(
        r"^[ \t]*---[ \t]*\n(?:[ \t]*\n)*^[ \t]*---[ \t]*$",
        "---",
        text,
        flags=re.MULTILINE,
    )


def format_inline_citations(text: str) -> str:
    """
    Turn compact (*citations* [1]...) markers into accessible citation chips.

    The numbered links keep their original anchors while CSS makes them smaller
    than body text, visually distinct, and easy to click or tap.
    """
    cluster = re.compile(
        r"\(\*citations?\*\s*"
        r"(?P<links>"
        r"(?:\[\d+\]\(#[^)]+\)(?:,\s*)?)+"
        r")\)",
        re.IGNORECASE,
    )
    link = re.compile(r"\[(?P<number>\d+)\]\((?P<href>#[^)]+)\)")

    def replace(match: re.Match[str]) -> str:
        links = []
        for item in link.finditer(match.group("links")):
            number = item.group("number")
            href = item.group("href")
            links.append(
                f'<a href="{href}" aria-label="Citation {number}">'
                f'[{number}]</a>'
            )

        if not links:
            return match.group(0)

        return (
            '<span class="inline-citations" aria-label="Citations">'
            + "".join(links)
            + "</span>"
        )

    return cluster.sub(replace, text)


def insert_recovery_diagnosis_link(
    text: str,
    page: "ReferencePage",
) -> str:
    """
    Add a non-bulleted diagnosis cross-link at the top of Refers to on each
    symptom recovery landing page. Canonical Markdown remains unchanged.
    """
    if page.kind != "recovery-overview" or not page.symptom_slug:
        return text

    diagnosis_url = (
        f"/reference/{page.symptom_slug}/diagnosis/"
    )
    sentence = (
        "For a fuller description of this symptom and the diagnostic "
        "techniques used to assess it, see "
        f"[Understanding & Diagnosis]({relative_url_liquid(diagnosis_url)})."
    )

    standalone = re.compile(
        r"(?P<label>^\*\*Refers to:\*\*[ \t]*$)",
        re.MULTILINE,
    )

    updated, count = standalone.subn(
        lambda match: match.group("label") + "\n\n" + sentence,
        text,
        count=1,
    )

    if count == 1:
        return updated

    inline = re.compile(
        r"^\*\*Refers to:\*\*[ \t]+(?P<description>.+?)\s*$",
        re.MULTILINE,
    )

    updated, count = inline.subn(
        lambda match: (
            "**Refers to:**\n\n"
            + sentence
            + "\n\n"
            + match.group("description").strip()
        ),
        text,
        count=1,
    )

    if count != 1:
        raise ValueError(
            "Recovery overview is missing the expected **Refers to:** label: "
            f"{page.source.relative_to(ROOT)}"
        )

    return updated


def insert_navigation_after_audience_sections(text: str) -> tuple[str, int]:
    """
    Insert previous/next controls after Person, Supporter and Clinician sections.

    The complete four-link audience block is the insertion marker. A block
    before the Person section is introductory navigation and is skipped. A
    block after Research and Sources is also skipped because the layout supplies
    the final previous/next control after the article.
    """
    pattern = re.compile(
        r"(?P<block>"
        r"\[For the Person With FND\]\(#for-the-person-with-fnd\)<br>[ \t]*\n"
        r"\[For Family, Friends, and Other Supporters\]"
        r"\(#for-family-friends-and-other-supporters\)<br>[ \t]*\n"
        r"\[For Clinicians and the Care Team\]"
        r"\(#for-clinicians-and-the-care-team\)<br>[ \t]*\n"
        r"\[Research and Sources\]\(#research-and-sources\)[ \t]*\n"
        r"(?:[ \t]*\n)*"
        r"[ \t]*---[ \t]*"
        r")",
        re.MULTILINE,
    )

    person_pos = text.find("## For the Person With FND")
    research_pos = text.find("## Research and Sources")

    matches = list(pattern.finditer(text))
    eligible = [
        match
        for match in matches
        if person_pos >= 0
        and match.start() > person_pos
        and (research_pos < 0 or match.start() < research_pos)
    ]

    for match in reversed(eligible):
        replacement = (
            match.group("block")
            + "\n\n{% include page-navigation.html %}\n"
        )
        text = text[: match.start()] + replacement + text[match.end() :]

    return text, len(eligible)


def extract_title(text: str, source: Path) -> str:
    match = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    if not match:
        raise ValueError(f"No level-1 title found in {source.relative_to(ROOT)}")
    return match.group(1).strip()


def course_page_title(page: CoursePage, text: str) -> str:
    """Render current module labels while retaining original source text."""
    title = extract_title(text, page.source)
    if page.kind == "module" and page.is_core:
        title = re.sub(r"^Module \d+\s*[—:]\s*", "", title)
    return title


def extract_course_status_and_authorship(
    text: str,
    source: Path,
) -> tuple[str, str]:
    match = re.search(
        r"^>\s*\*\*Working draft:\*\*\s*(.+?)\s*$",
        text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(
            f"No Working draft line found in {source.relative_to(ROOT)}"
        )

    wording = match.group(1).lower()

    if "automatically generated" in wording:
        authorship = "automatically-generated"
    elif "human authored" in wording:
        authorship = "human"
    else:
        authorship = "unspecified"

    return "working-draft", authorship


def extract_reference_editorial_status(
    text: str,
) -> tuple[str | None, str | None, str]:
    """
    Extract only obvious editorial draft/status blockquotes near the page top.

    Clinical explanatory blockquotes elsewhere are preserved.
    """
    for match in re.finditer(r"^>\s*(.+?)\s*$", text, re.MULTILINE):
        if match.start() > 3500:
            break

        wording = match.group(1).lower()
        editorial = any(
            phrase in wording
            for phrase in (
                "working draft",
                "draft in progress",
                "working inventory",
                "automatically generated expansion",
            )
        )
        if not editorial:
            continue

        if "human draft" in wording or "human authored" in wording:
            authorship = "human"
        elif "automatically generated" in wording:
            authorship = "automatically-generated"
        else:
            authorship = None

        cleaned = text[: match.start()] + text[match.end() :]
        return "working-draft", authorship, cleaned

    return None, None, text


def extract_last_reviewed(text: str) -> str | None:
    match = re.search(
        r"^\*Last reviewed:\s*(.+?)\*\s*$",
        text,
        re.MULTILINE | re.IGNORECASE,
    )
    return match.group(1).strip() if match else None


# Legacy lesson sources retain their editorial chronology for repository review.
# Match only standalone italicized, dated editorial notes, not evidence captions,
# research paragraphs, quotations, or ordinary narrative using similar words.
LESSON_EDITORIAL_NOTE = re.compile(
    r"^[ \t]*\*(?!\*)(?:"
    r"Last (?:reviewed|updated):|"
    r"Targeted editorial and evidence review|Evidence and readability review:|"
    r"First-pass editorial and source review:|Evidence and editorial review:|"
    r"Human-authored revision|Person and supporter sections human authored|"
    r"Plain-language draft|Initial draft:|Publication-readiness audit:|"
    r"The Person section was human-authored|Editorial Audit 1 and|"
    r"Authoring and review status:|Review status:|"
    r"Person section (?:editorially )?approved"
    r")[^\n]*?(?:"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2},?\s+\d{4}|"
    r"\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}"
    r")[^\n]*\*[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)


def strip_lesson_editorial_notes(text: str) -> str:
    """Keep dated editorial chronology in canonical sources, not lesson HTML."""
    return LESSON_EDITORIAL_NOTE.sub("", text)


def lesson_content_for_history(text: str) -> str:
    """Compare reader-facing lesson source, ignoring editorial-only changes."""
    text = strip_lesson_editorial_notes(text)
    text = remove_nav_blocks(remove_context_navigation(text))
    text = re.sub(r"^[ \t]*>\s*\*\*Working draft:\*\*[^\n]*$", "", text,
                  flags=re.MULTILINE)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    # Metadata removal must not create artificial blank-line differences. Keep
    # meaningful Markdown line breaks, indentation, prose, captions, and links.
    text = re.sub(r"\n(?:[ \t]*\n)+", "\n\n", text)
    return text.strip()


def git_output(root: Path, *args: str) -> str:
    """Read local repository history without invoking a shell."""
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    ).stdout


def lesson_last_updated(source: Path, root: Path = ROOT) -> str:
    """Return the author date of the latest committed lesson-content change.

    Walk the path's history, following renames and comparing content snapshots.
    A status-only audit commit or new site build cannot advance the date.
    Dates come from Git, never the current clock or a review-status note.
    """
    path = source.relative_to(root).as_posix()
    history = git_output(
        root, "log", "--follow", "--format=COMMIT %H %as",
        "--name-status", "--", path,
    )
    # Each record describes the file as it existed in that commit. A rename's
    # old path is needed only for the next (older) record.
    records = re.split(r"(?m)^COMMIT ", history)[1:]
    latest_content = None
    last_date = None
    for record in records:
        header, *changes = record.splitlines()
        sha, date = header.split()
        content = lesson_content_for_history(git_output(root, "show", f"{sha}:{path}"))
        if latest_content is not None and content != latest_content:
            return last_date
        latest_content, last_date = content, date
        for change in changes:
            fields = change.split("\t")
            if len(fields) == 3 and fields[0].startswith("R") and fields[2] == path:
                path = fields[1]
        # Stop at the creation of this lesson, rather than an earlier deleted
        # and unrelated file that might have used the same path.
        if any(change == f"A\t{path}" for change in changes):
            break
    if last_date is None:
        raise ValueError(f"No committed lesson history for {source.relative_to(root)}")
    return last_date



def extract_reference_description(text: str) -> tuple[str, str | None]:
    """
    Move one suitable introductory prose paragraph into page.description.

    Structured labels, lists, navigation blocks and headings stay in the body.
    """
    # A leading H2 is already body content, including Quick Reference links.
    # Do not promote its prose into the plain-text page description.
    first_heading = re.search(r"^##\s+", text, re.MULTILINE)
    search_area = text[:first_heading.start()] if first_heading else text

    offset = 0
    for block in re.split(r"(\n\s*\n)", search_area):
        block_start = offset
        offset += len(block)

        stripped = block.strip()
        if not stripped or re.fullmatch(r"\n\s*\n", block):
            continue

        first = stripped[0]
        if (
            first in "#>*-|<"
            or first.isdigit()
            or stripped.startswith("[")
            or stripped.startswith("**")
            or "<br>" in stripped
            or "{%" in stripped
        ):
            continue

        description = " ".join(
            line.strip()
            for line in stripped.splitlines()
        ).strip()

        if not description:
            continue

        before = text[:block_start]
        after = text[block_start + len(block):]
        cleaned = (before + after).lstrip("\n")
        return cleaned, description

    return text, None


def discover_course_pages() -> list[CoursePage]:
    """Discover one uniform current course: module-01..19 and 59 lessons."""
    readme = COURSE_ROOT / "README.md"
    if not readme.exists():
        raise ValueError("course/README.md is missing")
    pages = [CoursePage(source=readme, kind="course")]
    module_dirs = sorted(COURSE_ROOT.glob("module-*"))
    numbers = []
    lesson_total = 0

    for directory in module_dirs:
        match = MODULE_RE.match(directory.name)
        if not match or not directory.is_dir():
            raise ValueError(f"Unexpected course module folder: {directory.name}")
        number = int(match.group(1))
        if not directory.name.startswith(f"module-{number:02d}-"):
            raise ValueError(f"Module must have 2-digit filename prefix: {directory.name}")
        numbers.append(number)
        part = 1 if number <= 5 else 2 if number <= 8 else (
            3 if number <= 10 else 4 if number <= 16 else 5
        )
        intro = directory / "README.md"
        if not intro.exists():
            raise ValueError(f"Module overview missing: {intro}")
        pages.append(CoursePage(
            source=intro, kind="module", part_number=part,
            module_number=number,
        ))
        lessons = sorted(directory.glob("*.md"))
        lessons = [file for file in lessons if file.name != "README.md"]
        local_numbers = []
        for file in lessons:
            match = LESSON_RE.fullmatch(file.name)
            if not match:
                raise ValueError(f"Unexpected lesson filename: {file}")
            local = int(match.group(1))
            local_numbers.append(local)
            pages.append(CoursePage(
                source=file, kind="lesson", part_number=part,
                module_number=number, lesson_number=local,
            ))
            lesson_total += 1
        if local_numbers != list(range(1, len(local_numbers) + 1)):
            raise ValueError(f"Module {number} lesson numbers are not sequential")

    if numbers != list(range(1, EXPECTED_MODULES + 1)):
        raise ValueError(f"Expected modules 01..{EXPECTED_MODULES}: {numbers}")
    if lesson_total != EXPECTED_LESSONS:
        raise ValueError(f"Expected {EXPECTED_LESSONS} focused lessons, found {lesson_total}")
    return pages


def numbered_slug(source: Path) -> tuple[int, str]:
    match = NUMBERED_MD_RE.match(source.name)
    if not match:
        raise ValueError(
            f"Expected numbered Markdown filename: {source.relative_to(ROOT)}"
        )
    return int(match.group(1)), match.group(2)


def discover_reference_pages() -> list[ReferencePage]:
    """
    Discover only explicitly supported reader-facing Reference page patterns.

    reference/_internal/ is never traversed. Any unexpected Markdown elsewhere
    under reference/ fails the build so new publication types are deliberate.
    """
    pages: list[ReferencePage] = []
    unknown: list[Path] = []

    for source in sorted(REFERENCE_ROOT.rglob("*.md")):
        if INTERNAL_REFERENCE_ROOT in source.parents:
            continue

        rel = source.relative_to(REFERENCE_ROOT)
        parts = rel.parts

        page: ReferencePage | None = None

        if rel.as_posix() == "README.md":
            page = ReferencePage(
                source=source,
                kind="reference-home",
                public_url="/reference/",
                section="reference",
            )

        elif rel.as_posix() == "reference-index.md":
            page = ReferencePage(
                source=source,
                kind="reference-index",
                public_url="/reference/index/",
                section="reference",
            )

        elif rel.as_posix() in {
            "history-of-fnd.md",
            "professional-roles-in-fnd-care.md",
        }:
            # These cross-cutting topics share the existing reference layout.
            # Keep an explicit allowlist so working documents remain private.
            page = ReferencePage(
                source=source,
                kind="reference-topic",
                public_url=f"/reference/{source.stem}/",
                section="reference",
            )

        elif rel.as_posix() == "functional-cognitive-disorder.md":
            page = ReferencePage(
                source=source,
                kind="reference-topic",
                public_url="/reference/functional-cognitive-disorder/",
                section="reference",
                symptom_slug="functional-cognitive-disorder",
            )

        elif parts[0] == "co-occurring-conditions":
            if len(parts) == 2 and parts[1] == "README.md":
                page = ReferencePage(
                    source=source,
                    kind="co-occurring-home",
                    public_url="/reference/co-occurring/",
                    section="co-occurring",
                )
            elif len(parts) == 2:
                number, slug = numbered_slug(source)
                page = ReferencePage(
                    source=source,
                    kind="co-occurring-condition",
                    public_url=f"/reference/co-occurring/{slug}/",
                    section="co-occurring",
                    symptom_slug=slug,
                    number=number,
                )

        elif parts[0] == "biopsychosocial-experiences":
            if len(parts) == 2 and parts[1] == "README.md":
                page = ReferencePage(
                    source=source,
                    kind="biopsychosocial-home",
                    public_url="/reference/biopsychosocial-experiences/",
                    section="biopsychosocial",
                )
            elif len(parts) == 2:
                number, slug = numbered_slug(source)
                page = ReferencePage(
                    source=source,
                    kind="biopsychosocial-experience",
                    public_url=(
                        f"/reference/biopsychosocial-experiences/{slug}/"
                    ),
                    section="biopsychosocial",
                    symptom_slug=slug,
                    number=number,
                )

        elif parts[0] == "diagnostic-concepts":
            if len(parts) == 2 and parts[1] == "README.md":
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-concepts-home",
                    public_url="/reference/diagnosis/concepts/",
                    section="diagnosis",
                )
            elif len(parts) == 2:
                number, _slug = numbered_slug(source)
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-concept",
                    public_url=f"/reference/diagnosis/concepts/{number}/",
                    section="diagnosis",
                    number=number,
                )

        elif parts[0] == "diagnostic-signs":
            if len(parts) == 2 and parts[1] == "README.md":
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-home",
                    public_url="/reference/diagnosis/",
                    section="diagnosis",
                )
            elif len(parts) == 2 and parts[1] == "diagnostic-index.md":
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-index",
                    public_url="/reference/diagnosis/index/",
                    section="diagnosis",
                )
            elif len(parts) == 2 and parts[1] == "scan-negative-cauda-equina.md":
                # Unnumbered overlap page, outside the 17 symptom categories.
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-overview",
                    public_url="/reference/scan-negative-cauda-equina/diagnosis/",
                    section="diagnosis",
                    symptom_slug="scan-negative-cauda-equina",
                )
            elif len(parts) == 2:
                number, slug = numbered_slug(source)
                page = ReferencePage(
                    source=source,
                    kind="diagnostic-overview",
                    public_url=f"/reference/{slug}/diagnosis/",
                    section="diagnosis",
                    symptom_slug=slug,
                    number=number,
                )
            elif len(parts) == 3:
                slug = reference_folder_slug(parts[1])
                if parts[2] == "README.md":
                    page = ReferencePage(
                        source=source,
                        kind="diagnostic-techniques-home",
                        public_url=(
                            f"/reference/{slug}/diagnosis/techniques/"
                        ),
                        section="diagnosis",
                        symptom_slug=slug,
                    )
                elif parts[2] == "technique-inventory.md":
                    page = ReferencePage(
                        source=source,
                        kind="diagnostic-inventory",
                        public_url=(
                            f"/reference/{slug}/diagnosis/inventory/"
                        ),
                        section="diagnosis",
                        symptom_slug=slug,
                    )
                else:
                    number, _technique_slug = numbered_slug(source)
                    page = ReferencePage(
                        source=source,
                        kind="diagnostic-technique",
                        public_url=(
                            f"/reference/{slug}/diagnosis/{number}/"
                        ),
                        section="diagnosis",
                        symptom_slug=slug,
                        number=number,
                    )

        elif parts[0] == "recovery-techniques":
            if len(parts) == 2 and parts[1] == "README.md":
                page = ReferencePage(
                    source=source,
                    kind="recovery-home",
                    public_url="/reference/recovery/",
                    section="recovery",
                )
            elif len(parts) == 2 and parts[1] == "collection-guide.md":
                page = ReferencePage(
                    source=source,
                    kind="recovery-guide",
                    public_url="/reference/recovery/guide/",
                    section="recovery",
                )
            elif len(parts) == 2 and parts[1] == "technique-index.md":
                page = ReferencePage(
                    source=source,
                    kind="recovery-index",
                    public_url="/reference/recovery/index/",
                    section="recovery",
                )
            elif len(parts) == 2 and parts[1] == "scan-negative-cauda-equina.md":
                # Unnumbered overlap page, outside the 17 symptom categories.
                page = ReferencePage(
                    source=source,
                    kind="recovery-overview",
                    public_url="/reference/scan-negative-cauda-equina/recovery/",
                    section="recovery",
                    symptom_slug="scan-negative-cauda-equina",
                )
            elif len(parts) == 2:
                number, slug = numbered_slug(source)
                page = ReferencePage(
                    source=source,
                    kind="recovery-overview",
                    public_url=f"/reference/{slug}/recovery/",
                    section="recovery",
                    symptom_slug=slug,
                    number=number,
                )
            elif len(parts) == 3:
                slug = reference_folder_slug(parts[1])
                if parts[2] == "README.md":
                    page = ReferencePage(
                        source=source,
                        kind="recovery-techniques-home",
                        public_url=(
                            f"/reference/{slug}/recovery/techniques/"
                        ),
                        section="recovery",
                        symptom_slug=slug,
                    )
                else:
                    number, _technique_slug = numbered_slug(source)
                    page = ReferencePage(
                        source=source,
                        kind="recovery-technique",
                        public_url=(
                            f"/reference/{slug}/recovery/{number}/"
                        ),
                        section="recovery",
                        symptom_slug=slug,
                        number=number,
                    )

        if page is None:
            unknown.append(source)
        else:
            pages.append(page)

    if unknown:
        formatted = "\n  - ".join(
            str(path.relative_to(ROOT))
            for path in unknown
        )
        raise ValueError(
            "Unclassified public Reference Markdown. Either add an explicit "
            "public route or move repository-only material under "
            f"reference/_internal/:\n  - {formatted}"
        )

    seen: dict[str, Path] = {}
    for page in pages:
        if page.public_url in seen:
            raise ValueError(
                "Duplicate public Reference URL "
                f"{page.public_url}: {seen[page.public_url]} and {page.source}"
            )
        seen[page.public_url] = page.source

    return pages


def ordered_reference_pages(
    pages: list[ReferencePage],
) -> list[ReferencePage]:
    """
    Return a stable reader-facing order for Previous/Next navigation.

    The sequence follows the Reference Library hierarchy rather than raw
    filesystem order: shared diagnosis concepts, symptom diagnosis, recovery,
    co-occurring conditions, biopsychosocial experiences, and other
    reference topics.
    """
    diagnostic_order = {
        page.symptom_slug: page.number
        for page in pages
        if page.kind == "diagnostic-overview"
        and page.symptom_slug
        and page.number is not None
    }
    recovery_order = {
        page.symptom_slug: page.number
        for page in pages
        if page.kind == "recovery-overview"
        and page.symptom_slug
        and page.number is not None
    }

    kind_rank = {
        "reference-home": 0,
        "reference-index": 1,
        "diagnostic-concepts-home": 2,
        "diagnostic-concept": 3,
        "diagnostic-home": 4,
        "diagnostic-index": 5,
        "diagnostic-overview": 6,
        "diagnostic-techniques-home": 6,
        "diagnostic-technique": 6,
        "diagnostic-inventory": 6,
        "reference-topic": 7,
        "recovery-home": 8,
        "recovery-guide": 9,
        "recovery-index": 10,
        "recovery-overview": 11,
        "recovery-techniques-home": 11,
        "recovery-technique": 11,
        "co-occurring-home": 12,
        "co-occurring-condition": 13,
        "biopsychosocial-home": 14,
        "biopsychosocial-experience": 15,
    }

    detail_rank = {
        "diagnostic-overview": 0,
        "diagnostic-techniques-home": 1,
        "diagnostic-technique": 2,
        "diagnostic-inventory": 999,
        "recovery-overview": 0,
        "recovery-techniques-home": 1,
        "recovery-technique": 2,
    }

    def key(page: ReferencePage) -> tuple[int, int, int, str]:
        rank = kind_rank.get(page.kind, 100)

        if page.kind.startswith("diagnostic-") and page.symptom_slug:
            symptom_number = diagnostic_order.get(page.symptom_slug, 999)
            detail_number = (
                page.number
                if page.kind == "diagnostic-technique"
                and page.number is not None
                else 0
            )
            return (
                rank,
                symptom_number,
                detail_rank.get(page.kind, 0) * 1000 + detail_number,
                page.public_url,
            )

        if page.kind.startswith("recovery-") and page.symptom_slug:
            symptom_number = recovery_order.get(page.symptom_slug, 999)
            detail_number = (
                page.number
                if page.kind == "recovery-technique"
                and page.number is not None
                else 0
            )
            return (
                rank,
                symptom_number,
                detail_rank.get(page.kind, 0) * 1000 + detail_number,
                page.public_url,
            )

        return (
            rank,
            page.number or 0,
            0,
            page.public_url,
        )

    return sorted(pages, key=key)


def build_global_navigation(
    course_pages: list[CoursePage],
    reference_pages: list[ReferencePage],
) -> dict[str, NavigationLinks]:
    """
    Build one complete Previous/Next sequence across the public site.

    Home and Contact are intentionally outside the controls. The reading path
    starts Home -> Course and continues through Course, Reference, Glossary,
    Booklets, Puzzles, Sitemap, and Additional Information. The last page
    returns to Home.
    """
    course_titles = {
        page.public_url: course_page_title(
            page, page.source.read_text(encoding="utf-8")
        )
        for page in course_pages
    }
    reference_titles = {
        page.public_url: extract_title(
            page.source.read_text(encoding="utf-8"),
            page.source,
        )
        for page in reference_pages
    }

    sequence: list[tuple[str, str]] = [
        ("/", "FND Education Project"),
    ]
    sequence.extend(
        (page.public_url, course_titles[page.public_url])
        for page in course_pages if page.is_core
    )
    sequence.extend(
        (page.public_url, reference_titles[page.public_url])
        for page in ordered_reference_pages(reference_pages)
    )
    sequence.extend(
        [
            ("/glossary/", "FND Terminology Glossary"),
            ("/booklets/", "Booklets"),
            ("/puzzles/", "Course Puzzles"),
            ("/sitemap/", "FND Education Site Map"),
            ("/about/", "Additional Project Information"),
        ]
    )

    navigation: dict[str, NavigationLinks] = {}

    for index, (url, _title) in enumerate(sequence):
        if url == "/":
            navigation[url] = NavigationLinks(
                previous_url=None,
                previous_title=None,
                next_url=None,
                next_title=None,
            )
            continue

        previous_url, previous_title = sequence[index - 1]

        if index + 1 < len(sequence):
            next_url, next_title = sequence[index + 1]
        else:
            next_url, next_title = sequence[0]

        navigation[url] = NavigationLinks(
            previous_url=previous_url,
            previous_title=previous_title,
            next_url=next_url,
            next_title=next_title,
        )

    # Legacy reading has its own sequence and never interrupts the new course.
    legacy = [page for page in course_pages if not page.is_core]
    for index, page in enumerate(legacy):
        previous = legacy[index - 1] if index else None
        following = legacy[index + 1] if index + 1 < len(legacy) else None
        navigation[page.public_url] = NavigationLinks(
            previous.public_url if previous else "/course/",
            course_titles[previous.public_url] if previous else "Current course",
            following.public_url if following else "/course/",
            course_titles[following.public_url] if following else "Current course",
        )
    return navigation


def clean_generated_area(name: str) -> None:
    """Erase one known generated web tree, preserving its .gitkeep."""
    area = WEB / name
    area.mkdir(parents=True, exist_ok=True)

    for child in area.iterdir():
        if child.name == ".gitkeep":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def copy_public_asset_trees() -> None:
    """
    Copy explicitly approved shared assets.

    Site-owned CSS, JavaScript and icons already live under web/assets and are
    not touched.
    """
    for dirname in ("illustrations", "images", "puzzles", "downloads"):
        src = ROOT / "assets" / dirname
        dst = WEB / "assets" / dirname

        if dst.exists():
            shutil.rmtree(dst)

        if src.exists():
            shutil.copytree(src, dst)

            # The puzzle README is published separately at /puzzles/.
            # Keep only downloadable puzzle assets under /assets/puzzles/.
            if dirname == "puzzles":
                copied_readme = dst / "README.md"
                if copied_readme.exists():
                    copied_readme.unlink()


def copy_referenced_asset(resolved: Path) -> None:
    """Copy a referenced non-Markdown repository file to the same public path."""
    resolved = resolved.resolve()

    try:
        relative = resolved.relative_to(ROOT.resolve())
    except ValueError:
        return

    if relative.parts and relative.parts[0] == "assets":
        return

    destination = WEB / relative
    destination.parent.mkdir(parents=True, exist_ok=True)

    if resolved.is_file():
        shutil.copy2(resolved, destination)


def relative_url_liquid(public_path: str) -> str:
    return "{{ " + yaml_string(public_path) + " | relative_url }}"


def is_internal_reference_path(path: Path) -> bool:
    """Return True when a repository path is under reference/_internal/."""
    try:
        path.resolve().relative_to(INTERNAL_REFERENCE_ROOT.resolve())
        return True
    except ValueError:
        return False


def rewrite_relative_links(
    markdown: str,
    source_file: Path,
    page_url_map: dict[Path, str],
) -> str:
    """
    Translate links in the generated website copy.

    - Published Markdown -> its website URL.
    - Internal Reference working material -> plain link text, never published.
    - Approved non-Markdown assets -> corresponding public asset path.
    - Other repository Markdown -> canonical GitHub source for now.
    - External URLs and same-page fragments -> unchanged.
    """
    pattern = re.compile(
        r"(?P<image>!)?"
        r"\[(?P<label>[^\]]*)\]"
        r"\((?P<target>[^)\s]+)\)"
    )

    def replace(match: re.Match[str]) -> str:
        target = match.group("target")

        if (
            target.startswith("#")
            or target.startswith("/")
            or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)
            or target.startswith("{{")
        ):
            return match.group(0)

        path_part, separator, fragment = target.partition("#")
        resolved = (source_file.parent / path_part).resolve()

        if not resolved.exists() and path_part.startswith("crosswords/"):
            fallback = (
                ROOT
                / "assets"
                / "puzzles"
                / "crosswords"
                / Path(path_part).name
            )
            if fallback.exists():
                resolved = fallback.resolve()

        if not resolved.exists():
            return match.group(0)

        if is_internal_reference_path(resolved):
            if match.group("image"):
                return ""
            return match.group("label")

        mapped_url = page_url_map.get(resolved)

        if mapped_url:
            public_path = mapped_url
            if separator:
                public_path += "#" + fragment
            return (
                f"{'!' if match.group('image') else ''}"
                f"[{match.group('label')}]"
                f"({relative_url_liquid(public_path)})"
            )

        try:
            relative = resolved.relative_to(ROOT.resolve())
        except ValueError:
            return match.group(0)

        if resolved.suffix.lower() == ".md":
            github_url = GITHUB_BLOB_BASE + relative.as_posix()
            if separator:
                github_url += "#" + fragment
            return (
                f"{'!' if match.group('image') else ''}"
                f"[{match.group('label')}]"
                f"({github_url})"
            )

        copy_referenced_asset(resolved)

        public_path = "/" + relative.as_posix()
        if separator:
            public_path += "#" + fragment

        return (
            f"{'!' if match.group('image') else ''}"
            f"[{match.group('label')}]"
            f"({relative_url_liquid(public_path)})"
        )

    return pattern.sub(replace, markdown)


def strip_course_header_material(
    text: str,
    source: Path,
    *,
    lesson: bool = False,
) -> tuple[str, str]:
    """Transform one course source page into its generated website body."""
    if lesson:
        # Remove chronology before extracting the opening description, so a
        # review note cannot become the lesson subtitle.
        text = strip_lesson_editorial_notes(text)
    text = remove_context_navigation(text)
    text = remove_nav_blocks(text)
    text = normalize_generated_horizontal_rules(text)
    text, _ = insert_navigation_after_audience_sections(text)

    text, count = re.subn(
        r"^#\s+.+?\s*$",
        "",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(
            f"Expected one opening H1 in {source.relative_to(ROOT)}"
        )

    text, count = re.subn(
        r"^>\s*\*\*Working draft:\*\*.*?\s*$",
        "",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(
            f"Expected one Working draft block in {source.relative_to(ROOT)}"
        )

    text = text.lstrip()
    parts = re.split(r"\n\s*\n", text, maxsplit=1)

    if len(parts) != 2:
        raise ValueError(
            f"Could not identify opening description in "
            f"{source.relative_to(ROOT)}"
        )

    description = " ".join(
        line.strip()
        for line in parts[0].splitlines()
    ).strip()
    body = parts[1].lstrip()

    body = re.sub(
        r"^\*Last reviewed:\s*.+?\*\s*$",
        "",
        body,
        flags=re.MULTILINE | re.IGNORECASE,
    )

    return body.strip() + "\n", description


def strip_reference_header_material(
    text: str,
    source: Path,
) -> tuple[
    str,
    str | None,
    str | None,
    str | None,
]:
    """Transform one reader-facing Reference source page."""
    text = remove_context_navigation(text)
    text = remove_nav_blocks(text)
    text = remove_plain_reference_breadcrumb(text)
    text = normalize_generated_horizontal_rules(text)
    text, _ = insert_navigation_after_audience_sections(text)

    text, count = re.subn(
        r"^#\s+.+?\s*$",
        "",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(
            f"Expected one H1 in {source.relative_to(ROOT)}"
        )

    status, authorship, text = extract_reference_editorial_status(text)
    text = text.lstrip()

    text, description = extract_reference_description(text)

    return (
        text.strip() + "\n",
        description,
        status,
        authorship,
    )


def render_course_front_matter(
    page: CoursePage,
    title: str,
    description: str,
    status: str,
    authorship: str,
    last_reviewed: str | None,
    navigation: NavigationLinks,
    last_updated: str | None = None,
    clinical_review_pending: bool = False,
) -> str:
    """Build Jekyll-only front matter for a generated course page."""
    lines = [
        "---",
        f"layout: {page.layout}",
        f"title: {yaml_string(title)}",
        f"description: {yaml_string(description)}",
        f"status: {status}",
        f"authorship: {authorship}",
        f"page_kind: {page.kind}",
    ]

    if page.part_number is not None:
        lines.append(f"part_number: {page.part_number}")
        lines.append(f"display_part_number: {page.display_part_number}")

    if page.module_number is not None:
        lines.extend(
            [
                f"module_number: {page.module_number}",
                f"display_module_number: {page.display_module_number}",
                f"earlier_edition: {str(not page.is_core).lower()}",
                f"course_progress_eligible: {str(page.progress_eligible).lower()}",
                f"module_url: "
                f"{yaml_string(page.module_url)}",
            ]
        )

    if page.lesson_number is not None:
        lines.append(f"lesson_number: {page.lesson_number}")

    if last_reviewed:
        lines.append(f"last_reviewed: {yaml_string(last_reviewed)}")
    if last_updated:
        lines.append(f"last_updated: {yaml_string(last_updated)}")
    if clinical_review_pending:
        lines.append("clinical_review_pending: true")

    if navigation.previous_url and navigation.previous_title:
        lines.extend(
            [
                f"previous_page_url: {yaml_string(navigation.previous_url)}",
                f"previous_page_title: {yaml_string(navigation.previous_title)}",
            ]
        )

    if navigation.next_url and navigation.next_title:
        lines.extend(
            [
                f"next_page_url: {yaml_string(navigation.next_url)}",
                f"next_page_title: {yaml_string(navigation.next_title)}",
            ]
        )

    lines.extend(
        [
            f"permalink: {page.public_url}",
            "---",
            "",
        ]
    )

    return "\n".join(lines)


def reference_context_label(page: ReferencePage) -> str:
    labels = {
        "reference-home": "REFERENCE LIBRARY",
        "reference-index": "REFERENCE LIBRARY",
        "reference-topic": "REFERENCE LIBRARY",
        "diagnostic-home": "REFERENCE · DIAGNOSIS",
        "diagnostic-index": "REFERENCE · DIAGNOSIS",
        "diagnostic-overview": "REFERENCE · DIAGNOSIS",
        "diagnostic-concepts-home": "REFERENCE · UNDERSTANDING DIAGNOSIS",
        "diagnostic-concept": "REFERENCE · UNDERSTANDING DIAGNOSIS",
        "diagnostic-techniques-home": "REFERENCE · DIAGNOSTIC TECHNIQUES",
        "diagnostic-inventory": "REFERENCE · DIAGNOSTIC TECHNIQUES",
        "diagnostic-technique": "REFERENCE · DIAGNOSTIC TECHNIQUE",
        "recovery-home": "REFERENCE · RECOVERY",
        "recovery-guide": "REFERENCE · RECOVERY",
        "recovery-index": "REFERENCE · RECOVERY",
        "recovery-overview": "REFERENCE · RECOVERY",
        "recovery-techniques-home": "REFERENCE · RECOVERY TECHNIQUES",
        "recovery-technique": "REFERENCE · RECOVERY TECHNIQUE",
        "co-occurring-home": "REFERENCE · CO-OCCURRING CONDITIONS",
        "co-occurring-condition": "REFERENCE · CO-OCCURRING CONDITION",
        "biopsychosocial-home": "REFERENCE · BIOPSYCHOSOCIAL EXPERIENCES",
        "biopsychosocial-experience": "REFERENCE · BIOPSYCHOSOCIAL EXPERIENCE",
    }
    return labels.get(page.kind, "REFERENCE LIBRARY")


def render_reference_front_matter(
    page: ReferencePage,
    title: str,
    description: str | None,
    status: str | None,
    authorship: str | None,
    navigation: NavigationLinks,
) -> str:
    """Build Jekyll-only front matter for a generated Reference page."""
    lines = [
        "---",
        f"layout: {page.layout}",
        f"title: {yaml_string(title)}",
        f"page_kind: {page.kind}",
        f"page_context_label: {yaml_string(reference_context_label(page))}",
        f"permalink: {page.public_url}",
    ]

    if description:
        lines.append(f"description: {yaml_string(description)}")

    if status:
        lines.append(f"status: {status}")

    if authorship:
        lines.append(f"authorship: {authorship}")

    if page.section:
        lines.append(f"reference_section: {page.section}")

    if page.symptom_slug:
        lines.extend(
            [
                f"symptom_slug: {yaml_string(page.symptom_slug)}",
                f"symptom_label: "
                f"{yaml_string(humanize_slug(page.symptom_slug))}",
            ]
        )

    if page.number is not None:
        lines.append(f"reference_number: {page.number}")

    if navigation.previous_url and navigation.previous_title:
        lines.extend(
            [
                f"previous_page_url: {yaml_string(navigation.previous_url)}",
                f"previous_page_title: {yaml_string(navigation.previous_title)}",
            ]
        )

    if navigation.next_url and navigation.next_title:
        lines.extend(
            [
                f"next_page_url: {yaml_string(navigation.next_url)}",
                f"next_page_title: {yaml_string(navigation.next_title)}",
            ]
        )

    lines.extend(["---", ""])
    return "\n".join(lines)


def extract_continue_target(source_text: str, source: Path) -> Path | None:
    """Resolve the authored NAV-CONTEXT Continue link, when it is public."""
    block = re.search(
        r"\\?<!--\s*NAV-CONTEXT:START\s*-->(.*?)"
        r"<!--\s*NAV-CONTEXT:END\s*-->",
        source_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not block:
        return None

    match = re.search(
        r"\*\*Continue:\*\*\s*\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)",
        block.group(1),
        re.IGNORECASE,
    )
    if not match:
        return None

    target = match.group(1).strip()
    if (
        target.startswith("/")
        or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)
    ):
        return None

    resolved = (source.parent / target).resolve()
    return resolved if resolved.exists() else None


def prepare_course(
    pages: list[CoursePage],
    page_url_map: dict[Path, str],
    navigation_map: dict[str, NavigationLinks],
) -> None:
    # The published dates must not silently become shallow-checkout dates.
    if git_output(ROOT, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise RuntimeError("Lesson update dates require full Git history; run git fetch --unshallow.")

    source_text_by_page = {
        page: page.source.read_text(encoding="utf-8")
        for page in pages
    }

    title_by_page = {
        page: course_page_title(page, source_text_by_page[page])
        for page in pages
    }

    errors: list[str] = []

    for index, page in enumerate(pages):
        try:
            source_text = source_text_by_page[page]
            title = title_by_page[page]

            status, authorship = extract_course_status_and_authorship(
                source_text,
                page.source,
            )
            is_lesson = page.kind == "lesson"
            last_reviewed = None if is_lesson else extract_last_reviewed(source_text)
            last_updated = lesson_last_updated(page.source) if is_lesson else None
            # Preserve the reader-facing clinical-review qualification without
            # publishing the internal editorial timeline.
            clinical_review_pending = is_lesson and bool(re.search(
                r"(?:independent )?clinical(?: and (?:community|lived-experience))? "
                r"review (?:is |remains )?pending", source_text, re.IGNORECASE,
            ))

            body, description = strip_course_header_material(
                source_text,
                page.source,
                lesson=is_lesson,
            )

            if page.kind == "lesson":
                section_nav_count = body.count(
                    "{% include page-navigation.html %}"
                )
                if section_nav_count != 3:
                    raise ValueError(
                        "Expected three audience-section navigation points; "
                        f"found {section_nav_count}"
                    )

            body = rewrite_relative_links(
                body,
                page.source,
                page_url_map,
            )
            body = format_inline_citations(body)
            if not page.is_core:
                body = (
                    "> **Earlier-edition reading:** This page remains available "
                    "at its original address. [Browse the current 19-module course]"
                    "({{ '/course/' | relative_url }}). Original lesson and puzzle "
                    "labels are retained.\n\n" + body
                )

            navigation = navigation_map[page.public_url]

            page.destination.parent.mkdir(parents=True, exist_ok=True)
            page.destination.write_text(
                render_course_front_matter(
                    page=page,
                    title=title,
                    description=description,
                    status=status,
                    authorship=authorship,
                    last_reviewed=last_reviewed,
                    navigation=navigation,
                    last_updated=last_updated,
                    clinical_review_pending=clinical_review_pending,
                )
                + body,
                encoding="utf-8",
            )

        except Exception as exc:
            errors.append(f"{page.source.relative_to(ROOT)}: {exc}")

    if errors:
        joined = "\n  - ".join(errors)
        raise RuntimeError(
            "Course preparation stopped because some pages did not match "
            f"the expected source pattern:\n  - {joined}"
        )


def build_reference_navigation(
    pages: list[ReferencePage],
    source_text_by_page: dict[ReferencePage, str],
) -> tuple[
    dict[ReferencePage, ReferencePage | None],
    dict[ReferencePage, ReferencePage | None],
]:
    """
    Use authored NAV-CONTEXT Continue links as the Reference reading sequence.

    Previous links are inferred only when exactly one public page points to the
    current page, avoiding invented navigation when several paths converge.
    """
    by_source = {
        page.source.resolve(): page
        for page in pages
    }

    next_by_page: dict[ReferencePage, ReferencePage | None] = {}
    incoming: dict[ReferencePage, list[ReferencePage]] = {
        page: []
        for page in pages
    }

    for page in pages:
        target = extract_continue_target(
            source_text_by_page[page],
            page.source,
        )
        next_page = by_source.get(target) if target else None
        next_by_page[page] = next_page
        if next_page is not None:
            incoming[next_page].append(page)

    previous_by_page: dict[ReferencePage, ReferencePage | None] = {}
    for page in pages:
        candidates = incoming[page]
        previous_by_page[page] = (
            candidates[0]
            if len(candidates) == 1
            else None
        )

    return previous_by_page, next_by_page


def prepare_reference(
    pages: list[ReferencePage],
    page_url_map: dict[Path, str],
    navigation_map: dict[str, NavigationLinks],
) -> None:
    source_text_by_page = {
        page: page.source.read_text(encoding="utf-8")
        for page in pages
    }

    title_by_page = {
        page: extract_title(source_text_by_page[page], page.source)
        for page in pages
    }

    errors: list[str] = []

    for page in pages:
        try:
            source_text = source_text_by_page[page]
            title = title_by_page[page]

            (
                body,
                description,
                status,
                authorship,
            ) = strip_reference_header_material(
                source_text,
                page.source,
            )

            body = insert_recovery_diagnosis_link(
                body,
                page,
            )
            body = rewrite_relative_links(
                body,
                page.source,
                page_url_map,
            )
            body = format_inline_citations(body)

            navigation = navigation_map[page.public_url]

            page.destination.parent.mkdir(parents=True, exist_ok=True)
            page.destination.write_text(
                render_reference_front_matter(
                    page=page,
                    title=title,
                    description=description,
                    status=status,
                    authorship=authorship,
                    navigation=navigation,
                )
                + body,
                encoding="utf-8",
            )

        except Exception as exc:
            errors.append(f"{page.source.relative_to(ROOT)}: {exc}")

    if errors:
        joined = "\n  - ".join(errors)
        raise RuntimeError(
            "Reference preparation stopped because some pages did not match "
            f"the expected source pattern:\n  - {joined}"
        )


def strip_resource_header(text: str, source: Path) -> str:
    """Remove repository-only header/navigation from a simple public resource."""
    text = remove_context_navigation(text)
    text = remove_nav_blocks(text)
    text = normalize_generated_horizontal_rules(text)

    text, count = re.subn(
        r"^#\s+.+?\s*$",
        "",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(
            f"Expected one H1 in {source.relative_to(ROOT)}"
        )

    return text.lstrip()


def render_resource_front_matter(
    title: str,
    description: str,
    context_label: str,
    public_url: str,
    layout: str = "resource",
    navigation: NavigationLinks | None = None,
) -> str:
    """Build front matter for simple public resource pages."""
    lines = [
        "---",
        f"layout: {layout}",
        f"title: {yaml_string(title)}",
        f"description: {yaml_string(description)}",
        f"page_context_label: {yaml_string(context_label)}",
        f"permalink: {public_url}",
    ]

    if navigation is not None:
        if navigation.previous_url and navigation.previous_title:
            lines.extend(
                [
                    f"previous_page_url: {yaml_string(navigation.previous_url)}",
                    f"previous_page_title: {yaml_string(navigation.previous_title)}",
                ]
            )
        if navigation.next_url and navigation.next_title:
            lines.extend(
                [
                    f"next_page_url: {yaml_string(navigation.next_url)}",
                    f"next_page_title: {yaml_string(navigation.next_title)}",
                ]
            )

    lines.extend(["---", ""])
    return "\n".join(lines)


def prepare_resource_page(
    source: Path,
    destination: Path,
    public_url: str,
    title: str,
    description: str,
    context_label: str,
    page_url_map: dict[Path, str],
    layout: str = "resource",
    navigation: NavigationLinks | None = None,
) -> None:
    """Generate one simple reader-facing resource from canonical Markdown."""
    if not source.exists():
        raise ValueError(f"Missing resource source: {source.relative_to(ROOT)}")

    text = source.read_text(encoding="utf-8")
    body = strip_resource_header(text, source)

    if layout == "home":
        body = re.sub(
            r"^\*\*.+?\*\*[ \t]*(?:\n+|$)",
            "",
            body,
            count=1,
            flags=re.DOTALL,
        ).lstrip()

    body = rewrite_relative_links(body, source, page_url_map)
    body = format_inline_citations(body)

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        render_resource_front_matter(
            title=title,
            description=description,
            context_label=context_label,
            public_url=public_url,
            layout=layout,
            navigation=navigation,
        )
        + body.strip()
        + "\n",
        encoding="utf-8",
    )


def read_config_scalar(name: str) -> str:
    """Read one simple scalar from web/_config.yml without adding YAML deps."""
    config = (WEB / "_config.yml").read_text(encoding="utf-8")
    match = re.search(
        rf"^{re.escape(name)}:\s*(.*?)\s*$",
        config,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"Missing {name} in web/_config.yml")

    value = match.group(1).strip()
    if (
        len(value) >= 2
        and value[0] == value[-1]
        and value[0] in {"'", '"'}
    ):
        value = value[1:-1]

    return value


def public_origin_with_base() -> str:
    """Return configured public origin including the current Pages base path."""
    origin = read_config_scalar("url").rstrip("/")
    baseurl = read_config_scalar("baseurl").strip()

    if baseurl and not baseurl.startswith("/"):
        baseurl = "/" + baseurl

    return origin + baseurl.rstrip("/")


def write_machine_sitemap(public_urls: list[str]) -> None:
    """Generate the search-engine sitemap from the final public route map."""
    origin = public_origin_with_base()
    routes = sorted(set(public_urls))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]

    for route in routes:
        if not route.startswith("/"):
            raise ValueError(f"Public URL must start with '/': {route}")

        if route == "/":
            absolute = origin + "/"
        else:
            absolute = origin + route

        lines.extend(
            [
                "  <url>",
                f"    <loc>{xml_escape(absolute)}</loc>",
                "  </url>",
            ]
        )

    lines.append("</urlset>")
    (WEB / "sitemap.xml").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    (WEB / "robots.txt").write_text(
        "User-agent: *\n"
        "Allow: /\n"
        f"Sitemap: {origin}/sitemap.xml\n",
        encoding="utf-8",
    )


def markdown_inline_to_plain_text(value: str) -> str:
    """Convert the glossary's inline Markdown to compact plain text."""
    value = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"[\*_`~]+", "", value)
    return re.sub(r"\s+", " ", value).strip()


def glossary_schema_fragment(value: str) -> str:
    """Return a conservative fallback identifier fragment."""
    fragment = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not fragment:
        raise ValueError(f"Glossary term has no usable identifier: {value!r}")
    return fragment


def load_glossary_type_map() -> dict[str, dict[str, str]]:
    """
    Load the reviewed internal semantic map for glossary terms.

    The map deliberately separates the lexical Schema.org DefinedTerm from the
    thing the term describes. semantic_type is therefore internal-only in this
    build; term_code is safe to expose as DefinedTerm.termCode.
    """
    if not GLOSSARY_TYPE_MAP.exists():
        raise ValueError(
            "Missing internal glossary type map: "
            f"{GLOSSARY_TYPE_MAP.relative_to(ROOT)}"
        )

    data = json.loads(GLOSSARY_TYPE_MAP.read_text(encoding="utf-8"))
    terms = data.get("terms")
    if not isinstance(terms, dict) or not terms:
        raise ValueError("Glossary type map has no terms object")

    normalized: dict[str, dict[str, str]] = {}
    seen_codes: set[str] = set()

    for name, entry in terms.items():
        if not isinstance(name, str) or not isinstance(entry, dict):
            raise ValueError("Glossary type map contains an invalid term entry")

        term_code = entry.get("term_code")
        semantic_type = entry.get("semantic_type")

        if not isinstance(term_code, str) or not term_code.strip():
            raise ValueError(f"Glossary map term {name!r} has no term_code")
        if not isinstance(semantic_type, str) or not semantic_type.strip():
            raise ValueError(
                f"Glossary map term {name!r} has no semantic_type"
            )
        if term_code in seen_codes:
            raise ValueError(f"Duplicate glossary term_code: {term_code!r}")

        seen_codes.add(term_code)
        normalized[name] = {
            "term_code": term_code,
            "semantic_type": semantic_type,
        }

    return normalized


def extract_glossary_defined_terms(
    text: str,
    type_map: dict[str, dict[str, str]],
) -> list[dict[str, object]]:
    """Extract explicit glossary entries and validate them against the map."""
    headings = list(re.finditer(r"^###\s+(.+?)\s*$", text, re.MULTILINE))
    if not headings:
        raise ValueError("Glossary contains no H3 term headings")

    heading_names = [
        markdown_inline_to_plain_text(match.group(1))
        for match in headings
    ]
    heading_set = set(heading_names)
    map_set = set(type_map)

    unmapped = sorted(heading_set - map_set)
    stale = sorted(map_set - heading_set)
    if unmapped or stale:
        details: list[str] = []
        if unmapped:
            details.append("unmapped: " + ", ".join(unmapped))
        if stale:
            details.append("stale map entries: " + ", ".join(stale))
        raise ValueError(
            "Glossary/type-map mismatch (" + "; ".join(details) + ")"
        )

    terms: list[dict[str, object]] = []
    seen_codes: set[str] = set()
    origin = public_origin_with_base()
    set_id = f"{origin}/glossary/#defined-term-set"

    for index, match in enumerate(headings):
        name = heading_names[index]
        block_end = (
            headings[index + 1].start()
            if index + 1 < len(headings)
            else len(text)
        )
        block = text[match.end():block_end]
        # A Kramdown attribute line belongs to the preceding term heading,
        # not its definition. Keep shareable IDs/classes out of schema text.
        block = re.sub(
            r"\A[ \t]*\n\{:[^\n]*\}[ \t]*(?:\n|$)",
            "",
            block,
        )
        lines = block.splitlines()

        paragraph_lines: list[str] = []
        started = False
        for raw_line in lines:
            line = raw_line.strip()

            if not started and not line:
                continue

            if not line:
                if started:
                    break
                continue

            if line.startswith("#"):
                break

            paragraph_lines.append(line)
            started = True

        description = markdown_inline_to_plain_text(
            " ".join(paragraph_lines)
        )
        if not description:
            raise ValueError(
                f"Glossary term {name!r} has no readable definition"
            )

        mapped = type_map[name]
        term_code = mapped["term_code"]
        if term_code in seen_codes:
            raise ValueError(f"Duplicate glossary term_code: {term_code!r}")
        seen_codes.add(term_code)

        terms.append(
            {
                "@type": "DefinedTerm",
                "@id": f"{origin}/glossary/#term-{term_code}",
                "termCode": term_code,
                "name": name,
                "description": description,
                "inDefinedTermSet": {"@id": set_id},
            }
        )

    return terms


def write_glossary_schema_data() -> None:
    """Generate DefinedTermSet data from the canonical glossary and type map."""
    text = GLOSSARY_SOURCE.read_text(encoding="utf-8")
    type_map = load_glossary_type_map()
    terms = extract_glossary_defined_terms(text, type_map)
    origin = public_origin_with_base()

    schema = {
        "@type": "DefinedTermSet",
        "@id": f"{origin}/glossary/#defined-term-set",
        "url": f"{origin}/glossary/",
        "name": "FND Terminology Glossary",
        "description": (
            "Plain-language explanations of terms used in FND research, "
            "clinical care, rehabilitation, and this project."
        ),
        "hasDefinedTerm": terms,
    }

    generated_dir = WEB / "_data" / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)
    (generated_dir / "glossary_schema.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )



def load_page_schema_policy() -> dict[str, object]:
    """Load and minimally validate the reviewed page-schema policy."""
    if not PAGE_SCHEMA_POLICY.exists():
        raise ValueError(
            "Missing internal page schema policy: "
            f"{PAGE_SCHEMA_POLICY.relative_to(ROOT)}"
        )

    data = json.loads(PAGE_SCHEMA_POLICY.read_text(encoding="utf-8"))

    required_maps = (
        "course_page_types",
        "reference_page_types",
        "resource_route_types",
    )
    for key in required_maps:
        value = data.get(key)
        if not isinstance(value, dict) or not value:
            raise ValueError(f"Page schema policy has no usable {key}")

        invalid = {
            item
            for item in value.values()
            if item not in {"WebPage", "CollectionPage"}
        }
        if invalid:
            raise ValueError(
                f"Page schema policy {key} has unsupported types: "
                + ", ".join(sorted(invalid))
            )

    return data


def generated_front_matter_value(path: Path, key: str) -> str | None:
    """Read one simple scalar from generated Jekyll front matter."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        raise ValueError(
            f"Generated page has no front matter: {path.relative_to(ROOT)}"
        )

    scalar = re.search(
        rf"^{re.escape(key)}:\s*(.*?)\s*$",
        match.group(1),
        re.MULTILINE,
    )
    if not scalar:
        return None

    value = scalar.group(1).strip()
    if not value:
        return None

    if value.startswith('"') and value.endswith('"'):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid generated JSON/YAML scalar {key!r} on "
                f"{path.relative_to(ROOT)}"
            ) from exc
        return str(decoded)

    return value


def absolute_public_url(route: str) -> str:
    """Return the configured canonical absolute URL for one pretty route."""
    origin = public_origin_with_base().rstrip("/")
    return origin + "/" if route == "/" else origin + route


def page_schema_id(route: str) -> str:
    """Return the stable page entity ID for one public route."""
    return absolute_public_url(route) + "#webpage"


def build_collection_children(
    course_pages: list[CoursePage],
    reference_pages: list[ReferencePage],
) -> dict[str, list[str]]:
    """
    Build high-confidence collection membership from the route model.

    These relations come from explicit page kinds and structural fields, never
    from scraping body links. Empty collections are omitted from hasPart.
    """
    children: dict[str, list[str]] = {}

    def add(parent: str, child: str) -> None:
        if parent == child:
            raise ValueError(f"Page cannot contain itself: {parent}")
        children.setdefault(parent, [])
        if child not in children[parent]:
            children[parent].append(child)

    # Home contains the site's main reader-facing resource collections.
    for child in (
        "/course/",
        "/reference/",
        "/glossary/",
        "/booklets/",
        "/puzzles/",
    ):
        add("/", child)

    # Course hierarchy: Course -> Modules -> Lessons.
    for page in course_pages:
        if page.kind == "module":
            add("/course/", page.public_url)
        elif page.kind == "lesson":
            add(page.module_url, page.public_url)

    # Reference root contains major collections and cross-cutting topics.
    by_kind: dict[str, list[ReferencePage]] = {}
    for page in reference_pages:
        by_kind.setdefault(page.kind, []).append(page)

    for kind in (
        "reference-index",
        "diagnostic-home",
        "recovery-home",
        "co-occurring-home",
        "biopsychosocial-home",
        "reference-topic",
    ):
        for page in by_kind.get(kind, []):
            add("/reference/", page.public_url)

    # Shared diagnostic concepts.
    for page in by_kind.get("diagnostic-concepts-home", []):
        add("/reference/diagnosis/", page.public_url)
    for page in by_kind.get("diagnostic-concept", []):
        add("/reference/diagnosis/concepts/", page.public_url)

    # Diagnosis collections.
    for page in by_kind.get("diagnostic-index", []):
        add("/reference/diagnosis/", page.public_url)
    for page in by_kind.get("diagnostic-overview", []):
        add("/reference/diagnosis/", page.public_url)
        add("/reference/diagnosis/index/", page.public_url)

    diagnosis_by_symptom: dict[str, list[ReferencePage]] = {}
    for page in reference_pages:
        if page.symptom_slug and page.kind in {
            "diagnostic-techniques-home",
            "diagnostic-technique",
            "diagnostic-inventory",
        }:
            diagnosis_by_symptom.setdefault(page.symptom_slug, []).append(page)

    for symptom, pages in diagnosis_by_symptom.items():
        techniques_home = (
            f"/reference/{symptom}/diagnosis/techniques/"
        )
        inventory = f"/reference/{symptom}/diagnosis/inventory/"

        existing_routes = {page.public_url for page in pages}
        technique_routes = sorted(
            page.public_url
            for page in pages
            if page.kind == "diagnostic-technique"
        )

        for route in technique_routes:
            if techniques_home in existing_routes:
                add(techniques_home, route)
            if inventory in existing_routes:
                add(inventory, route)

    # Recovery collections.
    for kind in ("recovery-guide", "recovery-index"):
        for page in by_kind.get(kind, []):
            add("/reference/recovery/", page.public_url)

    for page in by_kind.get("recovery-overview", []):
        add("/reference/recovery/", page.public_url)
        add("/reference/recovery/index/", page.public_url)

    recovery_by_symptom: dict[str, list[ReferencePage]] = {}
    for page in reference_pages:
        if page.symptom_slug and page.kind in {
            "recovery-techniques-home",
            "recovery-technique",
        }:
            recovery_by_symptom.setdefault(page.symptom_slug, []).append(page)

    for symptom, pages in recovery_by_symptom.items():
        techniques_home = (
            f"/reference/{symptom}/recovery/techniques/"
        )
        existing_routes = {page.public_url for page in pages}
        if techniques_home not in existing_routes:
            continue

        for page in sorted(pages, key=lambda item: item.public_url):
            if page.kind == "recovery-technique":
                add(techniques_home, page.public_url)

    # Co-occurring and lived-experience collections.
    for page in by_kind.get("co-occurring-condition", []):
        add("/reference/co-occurring/", page.public_url)

    for page in by_kind.get("biopsychosocial-experience", []):
        add("/reference/biopsychosocial-experiences/", page.public_url)

    return {
        route: sorted(routes)
        for route, routes in children.items()
    }


def write_page_schema_data(
    course_pages: list[CoursePage],
    reference_pages: list[ReferencePage],
) -> None:
    """
    Generate conservative page-level Schema.org nodes for every normal page.

    Page types come only from the reviewed internal policy. Titles and
    descriptions come from generated front matter. Collection membership comes
    only from explicit route structure. No page-specific medical concepts are
    inferred from prose.
    """
    policy = load_page_schema_policy()
    course_types = policy["course_page_types"]
    reference_types = policy["reference_page_types"]
    resource_types = policy["resource_route_types"]

    course_kind_set = {page.kind for page in course_pages}
    reference_kind_set = {page.kind for page in reference_pages}

    unknown_course = course_kind_set - set(course_types)
    unknown_reference = reference_kind_set - set(reference_types)

    # Policy may intentionally define a supported page kind that is not
    # currently instantiated. Newly discovered kinds, however, must never
    # receive an implicit schema type.
    if unknown_course or unknown_reference:
        raise ValueError(
            "Page schema policy/page discovery mismatch: "
            f"unknown course={sorted(unknown_course)}, "
            f"unknown reference={sorted(unknown_reference)}"
        )

    route_paths: dict[str, Path] = {
        page.public_url: page.destination
        for page in course_pages
    }
    route_paths.update(
        {
            page.public_url: page.destination
            for page in reference_pages
        }
    )
    route_paths.update(
        {
            "/": WEB / "index.md",
            "/contact/": WEB / "contact" / "index.md",
            "/about/": WEB / "about" / "index.md",
            "/glossary/": WEB / "glossary" / "index.md",
            "/booklets/": WEB / "booklets" / "index.md",
            "/puzzles/": WEB / "puzzles" / "index.md",
            "/sitemap/": WEB / "sitemap" / "index.md",
            "/search/": WEB / "search" / "index.html",
        }
    )

    expected_resource_routes = set(resource_types)
    actual_resource_routes = {
        "/",
        "/contact/",
        "/about/",
        "/glossary/",
        "/booklets/",
        "/puzzles/",
        "/sitemap/",
        "/search/",
    }
    if expected_resource_routes != actual_resource_routes:
        raise ValueError(
            "Page schema resource-route policy mismatch: "
            f"expected={sorted(expected_resource_routes)}, "
            f"actual={sorted(actual_resource_routes)}"
        )

    route_types: dict[str, str] = {}
    for page in course_pages:
        route_types[page.public_url] = str(course_types[page.kind])
    for page in reference_pages:
        route_types[page.public_url] = str(reference_types[page.kind])
    route_types.update(
        {
            route: str(schema_type)
            for route, schema_type in resource_types.items()
        }
    )

    if set(route_types) != set(route_paths):
        raise ValueError("Page schema route/type maps do not match")

    collection_children = build_collection_children(
        course_pages,
        reference_pages,
    )

    course_routes = {page.public_url for page in course_pages}
    reference_routes = {page.public_url for page in reference_pages}

    fnd_about = policy.get("fnd_about")
    if not isinstance(fnd_about, dict):
        raise ValueError("Page schema policy has no fnd_about object")
    fnd_routes = set(fnd_about.get("routes", []))
    if fnd_about.get("course"):
        fnd_routes.update(course_routes)
    if fnd_about.get("reference"):
        fnd_routes.update(reference_routes)

    origin = public_origin_with_base().rstrip("/")
    website_id = f"{origin}/#website"
    organization_id = f"{origin}/#organization"
    fnd_id = f"{origin}/#functional-neurological-disorder"
    glossary_set_id = f"{origin}/glossary/#defined-term-set"

    page_schema: dict[str, dict[str, object]] = {}

    for route in sorted(route_paths):
        path = route_paths[route]
        title = generated_front_matter_value(path, "title")
        description = generated_front_matter_value(path, "description")

        if not title:
            raise ValueError(
                f"Page schema source has no title: {path.relative_to(ROOT)}"
            )

        node: dict[str, object] = {
            "@type": route_types[route],
            "@id": page_schema_id(route),
            "url": absolute_public_url(route),
            "name": title,
            "inLanguage": "en",
            "isPartOf": {"@id": website_id},
            "publisher": {"@id": organization_id},
        }

        if description:
            node["description"] = description

        if route in fnd_routes:
            node["about"] = {"@id": fnd_id}

        child_routes = collection_children.get(route, [])
        if child_routes:
            if route_types[route] != "CollectionPage":
                raise ValueError(
                    f"Only CollectionPage may receive generated hasPart: "
                    f"{route}"
                )

            unknown_children = [
                child
                for child in child_routes
                if child not in route_types
            ]
            if unknown_children:
                raise ValueError(
                    f"Unknown collection children on {route}: "
                    + ", ".join(unknown_children)
                )

            node["hasPart"] = [
                {"@id": page_schema_id(child)}
                for child in child_routes
            ]

        if route == "/glossary/" and policy.get("glossary_main_entity"):
            node["mainEntity"] = {"@id": glossary_set_id}

        page_schema[route] = node

    generated_dir = WEB / "_data" / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)
    (generated_dir / "page_schema.json").write_text(
        json.dumps(page_schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_generated_page_data(pages: list[CoursePage]) -> None:
    """
    Keep the small generated course data files for compatibility.

    Current layouts read structural navigation directly from generated page
    front matter; these files remain rebuildable and may support future indexes.
    """
    generated_dir = WEB / "_data" / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)

    page_lines: list[str] = []

    for page in pages:
        page_lines.extend(
            [
                f"{yaml_string(page.jekyll_path)}:",
                f"  kind: {page.kind}",
                f"  course_url: {yaml_string('/course/')}",
            ]
        )

        if page.part_number is not None:
            page_lines.append(f"  part_number: {page.part_number}")

        if page.module_number is not None:
            page_lines.extend(
                [
                    f"  module_number: {page.module_number}",
                    f"  module_url: "
                    f"{yaml_string(page.module_url)}",
                ]
            )

        if page.lesson_number is not None:
            page_lines.append(f"  lesson_number: {page.lesson_number}")

    (generated_dir / "pages.yml").write_text(
        "\n".join(page_lines) + "\n",
        encoding="utf-8",
    )

    (generated_dir / "navigation.yml").write_text(
        "{}\n",
        encoding="utf-8",
    )



def write_course_progress_manifest(pages: list[CoursePage]) -> None:
    """Generate the exact 19-module/57-lesson learner contract from source.

    All lessons are publicly readable, whether or not accounts are enabled.
    IDs are the canonical module/local-lesson numbers, not old syllabus keys.
    """
    source = COURSE_ROOT / "README.md"
    matches = re.findall(
        r"^## Part (One|Two|Three|Four|Five):\s*(.+?)\s*$",
        source.read_text(encoding="utf-8"), re.MULTILINE,
    )
    labels = {"One": 1, "Two": 2, "Three": 3,
              "Four": 4, "Five": 5}
    titles = {labels[word]: title for word, title in matches}
    if len(matches) != 5 or set(titles) != set(range(1, 6)):
        raise ValueError("Canonical course must have five named sequential Parts")
    parts = {n: {"number": n, "title": titles[n], "modules": []}
             for n in range(1, 6)}
    modules = {}
    ids = set()
    urls = set()

    for page in pages:
        if page.kind == "course":
            continue
        if page.part_number not in parts or page.module_number not in range(1, 20):
            raise ValueError("Course module/Part numbering outside 19-module contract")
        if page.kind == "module":
            if page.module_number in modules:
                raise ValueError("Duplicate course module")
            title = course_page_title(
                page, page.source.read_text(encoding="utf-8")
            )
            group = {
                "number": page.module_number, "title": title,
                "url": page.public_url, "lessons": [],
            }
            modules[page.module_number] = group
            parts[page.part_number]["modules"].append(group)
        elif page.kind == "lesson":
            if page.module_number not in modules or not page.lesson_number:
                raise ValueError("Course lesson without preceding module")
            lesson_id = f"m{page.module_number}-{page.lesson_number}"
            expected = f"/course/m{page.module_number}/{page.lesson_number}/"
            if page.public_url != expected or lesson_id in ids or expected in urls:
                raise ValueError("Course lesson ID or URL mismatch/collision")
            ids.add(lesson_id)
            urls.add(expected)
            modules[page.module_number]["lessons"].append({
                "id": lesson_id,
                "title": extract_title(
                    page.source.read_text(encoding="utf-8"), page.source
                ),
                "url": page.public_url,
                "progressEligible": True,
            })
    if (len(modules) != 19 or len(ids) != 57 or
            [m for part in parts.values() for m in
             [item["number"] for item in part["modules"]]] != list(range(1, 20))):
        raise ValueError("Expected exactly 19 sequential modules / 57 unique lessons")
    data = {
        "version": 2,
        "parts": list(parts.values()),
        "earlierModules": [],
        "eligibleLessonCount": 57,
    }
    destination = WEB / "assets" / "data" / "course-progress.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    course_pages = discover_course_pages()
    reference_pages = discover_reference_pages()

    clean_generated_area("course")
    clean_generated_area("reference")
    clean_generated_area("glossary")
    clean_generated_area("booklets")
    clean_generated_area("puzzles")
    clean_generated_area("contact")
    clean_generated_area("about")
    clean_generated_area("sitemap")

    generated_home = WEB / "index.md"
    if generated_home.exists():
        generated_home.unlink()

    copy_public_asset_trees()

    page_url_map = {
        page.source.resolve(): page.public_url
        for page in course_pages
    }
    page_url_map.update(
        {
            page.source.resolve(): page.public_url
            for page in reference_pages
        }
    )
    page_url_map[HOME_SOURCE.resolve()] = "/"
    page_url_map[GLOSSARY_SOURCE.resolve()] = "/glossary/"
    page_url_map[BOOKLETS_SOURCE.resolve()] = "/booklets/"
    page_url_map[PUZZLES_SOURCE.resolve()] = "/puzzles/"
    page_url_map[CONTACT_SOURCE.resolve()] = "/contact/"
    page_url_map[ADDITIONAL_INFO_SOURCE.resolve()] = "/about/"
    page_url_map[HUMAN_SITEMAP_SOURCE.resolve()] = "/sitemap/"

    navigation_map = build_global_navigation(
        course_pages,
        reference_pages,
    )

    prepare_course(
        course_pages,
        page_url_map,
        navigation_map,
    )
    prepare_reference(
        reference_pages,
        page_url_map,
        navigation_map,
    )

    prepare_resource_page(
        source=HOME_SOURCE,
        destination=WEB / "index.md",
        public_url="/",
        title="FND Education Project",
        description=(
            "Free, evidence-informed education about Functional Neurological "
            "Disorder for people with FND, supporters, and clinicians."
        ),
        context_label="FND EDUCATION PROJECT",
        page_url_map=page_url_map,
        layout="home",
        navigation=None,
    )

    prepare_resource_page(
        source=CONTACT_SOURCE,
        destination=WEB / "contact" / "index.md",
        public_url="/contact/",
        title="Contact the FND Education Project",
        description=(
            "Contact the FND Education Project or volunteer as a contributor "
            "or reviewer."
        ),
        context_label="CONTACT",
        page_url_map=page_url_map,
        navigation=None,
    )

    prepare_resource_page(
        source=ADDITIONAL_INFO_SOURCE,
        destination=WEB / "about" / "index.md",
        public_url="/about/",
        title="Additional Project Information",
        description=(
            "Project purpose, editorial approach, authorship, evidence "
            "standards, planned supporter material, and documentation links."
        ),
        context_label="ABOUT THE PROJECT",
        page_url_map=page_url_map,
        navigation=navigation_map["/about/"],
    )

    prepare_resource_page(
        source=GLOSSARY_SOURCE,
        destination=WEB / "glossary" / "index.md",
        public_url="/glossary/",
        title="FND Terminology Glossary",
        description=(
            "Plain-language explanations of terms used in FND research, "
            "clinical care, rehabilitation, and this project."
        ),
        context_label="GLOSSARY",
        page_url_map=page_url_map,
        navigation=navigation_map["/glossary/"],
    )

    prepare_resource_page(
        source=BOOKLETS_SOURCE,
        destination=WEB / "booklets" / "index.md",
        public_url="/booklets/",
        title="Booklets",
        description=(
            "Free FND Education Project booklet resources and booklet "
            "projects being prepared for readers."
        ),
        context_label="BOOKLETS",
        page_url_map=page_url_map,
        navigation=navigation_map["/booklets/"],
    )

    prepare_resource_page(
        source=PUZZLES_SOURCE,
        destination=WEB / "puzzles" / "index.md",
        public_url="/puzzles/",
        title="Course Puzzles",
        description=(
            "Printable puzzles connected to FND Education Project course "
            "pages and terminology."
        ),
        context_label="PUZZLES",
        page_url_map=page_url_map,
        navigation=navigation_map["/puzzles/"],
    )

    prepare_resource_page(
        source=HUMAN_SITEMAP_SOURCE,
        destination=WEB / "sitemap" / "index.md",
        public_url="/sitemap/",
        title="FND Education Site Map",
        description=(
            "Browse the current course, Reference Library, glossary, "
            "research links, and project documentation."
        ),
        context_label="SITE MAP",
        page_url_map=page_url_map,
        navigation=navigation_map["/sitemap/"],
    )

    public_urls = [
        "/",
        "/contact/",
        "/about/",
        "/glossary/",
        "/booklets/",
        "/puzzles/",
        "/sitemap/",
        *[page.public_url for page in course_pages],
        *[page.public_url for page in reference_pages],
    ]
    write_machine_sitemap(public_urls)
    write_generated_page_data(course_pages)
    write_course_progress_manifest(course_pages)
    write_glossary_schema_data()
    write_page_schema_data(course_pages, reference_pages)

    module_count = sum(
        page.kind == "module"
        for page in course_pages
    )
    lesson_count = sum(
        page.kind == "lesson"
        for page in course_pages
    )
    internal_count = (
        len(list(INTERNAL_REFERENCE_ROOT.rglob("*.md")))
        if INTERNAL_REFERENCE_ROOT.exists()
        else 0
    )

    print("Prepared Jekyll website source.")
    print("  Course landing pages:       1")
    print(f"  Module landing pages:       {module_count}")
    print(f"  Course lessons:             {lesson_count}")
    print(f"  Total generated course:     {len(course_pages)}")
    print(f"  Public Reference pages:     {len(reference_pages)}")
    print("  Homepage:                   1")
    print("  Contact pages:              1")
    print("  Additional info pages:      1")
    print("  Glossary pages:             1")
    print("  Booklet landing pages:      1")
    print("  Puzzle landing pages:       1")
    print("  Human sitemap pages:        1")
    print(f"  Internal Reference ignored: {internal_count}")
    print(f"  Total public routes:        {len(set(public_urls))}")
    print("  Module pattern:             /course/m{module}/")
    print("  Lesson pattern:             /course/m{module}/{lesson}/")
    print("  Reference root:             /reference/")
    print("  Canonical Markdown files:   unchanged")


if __name__ == "__main__":
    main()
