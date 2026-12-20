# Repository Change and Page Maintenance Policy

<!-- NAV-BREADCRUMB:START -->
[Home](../../README.md) › Project Documentation › **Repository Change and Page Maintenance Policy**
<!-- NAV-BREADCRUMB:END -->

Use this checklist whenever a course or reference page is added, removed, renamed or moved. Open only the policy point needed for the change. The top-level numbered points are the only drill-down controls.

> **Basic rule:** A page is not fully added, removed, renamed or moved until its navigation, indexes, counts, cross-links, evidence records and site map agree with the change.

## Course modules and pages

<details>
<summary><strong>1. Add a course module</strong></summary>

1. Create the numbered module folder in the correct course part.
2. Add a short `README.md` module overview and the planned focused pages, following the structure and audience sections used by neighbouring modules.
3. Add forward navigation from the previous module’s last page to the new overview, through every new page, and onward to the next existing module when there is one.
4. Add the module and every page to the [course index](../../course/README.md), [site map](../../SITEMAP.md), detailed syllabus and the relevant file in `docs/project/syllabus/`.
5. Update every stated module, overview, focused-page and total-page count in the main README and project documentation.
6. Add or update glossary terms, citation records, research notes and related reference-page links introduced by the module.

</details>

<details>
<summary><strong>2. Add a focused course page to an existing module</strong></summary>

1. Use the next logical numbered filename unless an approved reordering requires renaming later pages.
2. Add the page to its module overview, the course index, the site map, the detailed syllabus and the module’s syllabus file.
3. Update the previous and next reading links so the module remains one uninterrupted route.
4. Update focused-page and total-page counts wherever they appear.
5. Add the page’s research package, compact citation table and central citation-index links before changing its evidence-review status.
6. Add relevant glossary and reference-library cross-links without duplicating the full explanation. When deeper canonical reference material exists, add a short **Further reading in the Reference Library** block near the end of the course page, before its Continue/Next navigation.

</details>

<details>
<summary><strong>3. Remove, rename or move a course module or page</strong></summary>

1. Decide whether the old path needs a redirect or short moved-page notice so existing links are not silently broken.
2. Remove or change the entry in the module overview, course index, site map, detailed syllabus and relevant module syllabus file.
3. Repair the previous and next reading links on both sides of the change.
4. Search the whole repository for the old title, filename and path; update every course, reference, glossary, research and project-documentation link.
5. Update all affected module and page counts.
6. Keep stable citation IDs even when their last current-use link is removed; record that the source is not currently used rather than renumbering later sources.

</details>

## Public lesson update dates

Every lesson displays one **Last updated** date, determined from the most recent committed change to its reader-facing Markdown (including any audience section, introduction, figures/captions and Research and Sources). A review or authorship-status change alone does not advance that date, and neither does a site rebuild. Preserve detailed approval dates, audit findings and review chronology in internal handoffs or repository-only comments rather than public lesson headings. Keep clinical-review status and evidence limitations accurate; the date is not a claim of independent clinical approval. Website preparation requires a Git checkout with full history (`git fetch --unshallow` if necessary).

## Person lesson reflections and activities

For **every newly authored or revised** `For the Person With FND` section, follow the [Thought, Heart, and Activity authoring standard](../../reference/_internal/course/thought-heart-activity-authoring-standard.md). Review the [course-wide inventory](../../reference/_internal/course/thought-heart-activity-inventory.md) for prior lessons so the new Thought, Heart and Activity reinforce the lesson's central learning without repeating generic questions.

**Same-PR maintenance is required:** Once a Person section and its end prompts are approved, regenerate the inventory with `python tools/course/build_thought_heart_activity_inventory.py` and commit it alongside the lesson. Run `python tools/course/build_thought_heart_activity_inventory.py --check` as a consistency check from a checkout containing the current approved base branch and the proposed changes. When the project lead deliberately defers end prompts (as in Module 12), document that decision in the editorial handoff and preserve the missing items in the inventory until they are approved. The generated record is not a clinical or editorial approval.

## Reference pages

<details>
<summary><strong>4. Add a diagnostic-sign reference page</strong></summary>

1. Confirm that the page describes positive clinical evidence and its limits, not a self-diagnostic test or diagnosis by exclusion.
2. Follow the [diagnostic ownership plan](diagnostic-expansion-preparation.md) and [authoring structures](diagnostic-page-authoring-structures.md). Symptom pages keep a short Quick Reference and audience sections. Individual technique pages use clinician-focused topic sections, accessible blockquote definitions and topic navigation; they do not repeat separate person/supporter sections. Shared concepts own recurring explanation. Every educational page needs its own citations and appropriate safety/interpretation boundaries.
3. Add it to the diagnostic collection index, reference-library landing page, detailed reference index and site map.
4. Pair it with the matching recovery page, or state why no recovery page is ready and link to the closest safe material.
5. Update the former last page’s navigation and give the new page a previous-page link; repair both directions if the page is inserted between existing pages.
6. Update reference-page counts, scope statements, glossary terms, related course links and the central citation index.

</details>

<details>
<summary><strong>5. Add a recovery-technique reference page</strong></summary>

1. Add a numbered page in `reference/recovery-techniques/` paired to the diagnostic page.
2. Before expanding an existing symptom into detailed pages, record its original commit and numbered entries. Map every entry to its destination. Explain splits and combinations, identify any omitted example, and give added interventions their own source and rationale. Keep additional safety, access, specialist-review and planning pages visibly separate from the original list. There is no target page count; report original entries and document totals separately. Follow the [history-audit example](recovery-technique-history-audit.md).
3. Separate research-supported, consensus, emerging and community-reported material; state when evidence applies only to a broader programme or another symptom group.
4. Include practical person, supporter and clinician sections, episode or flare guidance, safety limits, reassessment triggers and continuing support when improvement is limited.
5. Add the page and every indexed technique to the recovery collection guide and master technique index.
6. Add it to the reference-library landing page, detailed reference index and site map, then update the former last page and all relevant cross-links.
7. Update reference-page counts, scope statements, central citations and any community source notebook affected by the new material.

</details>

<details>
<summary><strong>6. Remove, rename or move a reference page</strong></summary>

1. Decide whether the old path needs a redirect or short moved-page notice.
2. Repair collection-order navigation on the pages before and after it.
3. Update its paired diagnostic or recovery page, collection README, separate collection index or guide, reference-library landing page, detailed reference index, master technique index and site map.
4. Search the repository for the old title, filename and path; update course, glossary, research, community-notebook and project-documentation links.
5. Update all affected collection counts and scope statements.
6. Preserve stable citation IDs and exact source history even if a source becomes unused.

</details>

## Navigation, indexes and counts

<details>
<summary><strong>7. Change numbered-page navigation</strong></summary>

1. Treat collection order as a chain: each page points to the correct previous and next destination.
2. When appending a page, replace the former last page’s end-of-collection state with a `Continue` link to the new page.
3. Give the new last page a `Previous in this collection` link and keep its collection, paired-page, course and global navigation links.
4. When inserting or removing a page, check both neighbouring pages rather than editing only the changed page.
5. If filenames are renumbered, search for every old numbered path and repair incoming links before the change is complete.

</details>

<details>
<summary><strong>8. Update indexes, maps and stated totals</strong></summary>

1. Keep a folder `README.md` short and reader-facing: explain the folder and link its nested folders or major sections clearly.
2. Use a separately named index page when a catalogue is long, such as the course-illustration or reference index. A compact collection, such as the current puzzles collection, may keep its linked index directly in the README.
3. Treat user-created folders and filenames as deliberate. Do not rename, move or remove them—including revision dates and descriptors such as `easy` or `answer-key`—unless the project lead explicitly directs that change.
4. Update the closest module overview, collection index or collection guide first.
5. Update the course index or reference-library landing page, detailed reference index, main README and site map.
6. Update the detailed syllabus, planned repository structure, project status and other documents that describe the changed scope.
7. Update master lists such as the technique index, glossary and citation index when their subject matter changes.
8. Whenever `SITEMAP.md` changes, run the site preparation and validation pipeline. `tools/site/prepare_site.py` generates the public `sitemap.xml` from the final route map, and `tools/site/validate.py` checks its route count, duplicates and publication boundary. Do not hand-maintain a separate root XML sitemap.
9. Search for the old count and the old scope phrase, including forms such as “all 13,” “same 13,” “13 presentations” and “26 pages.”
10. Use exact current totals rather than words such as “about” when the repository can be counted.

</details>

## Evidence and community material

<details>
<summary><strong>9. Add, change or stop using a research source</strong></summary>

1. Follow the [research and citation policy](research-and-citation-policy.md) and [evidence standard](evidence-standard.md).
2. Assign each new source the next stable `FND-CIT` ID; never renumber or reuse an existing ID.
3. Add a full entry and a current-use link to the central [citation index](../../research/citation-index.md).
4. Give every standalone educational page its own compact citation and link the stable ID back to the index.
5. State the source type, population, limitations and whether support is direct, broader, adjacent, consensus-based or emerging.
6. If a source is no longer used, remove its page-use links but retain its stable index record and note that it is not currently used.

</details>

<details>
<summary><strong>10. Add, change or remove a community quotation</strong></summary>

1. Use only material that is publicly accessible and link directly to the source post or comment where possible.
2. Keep quotations short, exact, de-identified in the page text and accompanied by the context needed to avoid changing their meaning.
3. Label every quotation as lived experience, not proof, medical advice, mechanism or a cure claim.
4. Do not turn one person’s technique into a project **L** recommendation; the same basic practice needs at least two independent qualifying reports and a safety review.
5. Record conflicting, neutral and adverse experiences when they materially change interpretation; do not manufacture a balanced quote set when sources are missing.
6. Update the relevant community source notebook and remove a quotation if privacy, consent, accuracy, source stability or safety concerns cannot be resolved.

</details>

## Verification and review

<details>
<summary><strong>11. Run the pre-commit content check</strong></summary>

1. Search for old paths, titles, counts and scope wording.
2. Check every changed relative Markdown link and every new citation anchor.
3. Confirm paired diagnostic and recovery links work in both directions.
4. Confirm collection-order, breadcrumb, related-page and global navigation links.
5. Check that working-draft, review-status and evidence-search dates are accurate.
6. Check the [clinician-awareness principles](core-principles.md#write-with-the-whole-clinical-team-in-mind): likely professional users, accessible familiar terminology, limits of brief/standard assessments, and the connection to daily function, support needs, quality of life and mental health. Confirm that implications are sourced or clearly identified as questions/inferences; do not equate a positive sign or normal score with low disability. Apply proportionately to the page rather than duplicating every domain.
7. Run the repository’s available formatting, link and site-build checks, then review the rendered pages where layout may have changed.

</details>

<details>
<summary><strong>12. Record the change for human review</strong></summary>

1. In the commit or pull request, list pages added, removed, renamed or moved.
2. Name every index, count, navigation chain and policy document updated.
3. Summarize the evidence added and its main limitations.
4. Identify community quotations separately from research and note privacy or representativeness limits.
5. Record the checks run and any known gaps.
6. State which human, clinical, lived-experience, accessibility or privacy reviews remain pending; an automatically generated draft is not silently promoted to approved material.

</details>

*Policy created: September 1, 2026 · Repository-maintainer review pending*

<!-- NAV-CONTEXT:START -->
**Project:** [Project status](project-status.md) · [Core principles](core-principles.md) · [Research and citation policy](research-and-citation-policy.md)

**Navigate:** [Home](../../README.md) · [Course](../../course/README.md) · [Reference Library](../../reference/README.md) · [Site Map](../../SITEMAP.md)
<!-- NAV-CONTEXT:END -->
