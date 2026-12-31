"""docs/design/version-retrieval.md, parts 1 and 4: which version of a document an answer uses."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from uuid import UUID

from app.repositories.document_repository import VersionFacts
from app.retrieval.models import HybridRetrievalHit


def version_groups(facts: Mapping[UUID, VersionFacts]) -> list[frozenset[UUID]]:
    """The documents of one chain together; a document without another version is alone."""
    groups: list[frozenset[UUID]] = []
    for document_id, fact in facts.items():
        linked = fact.replaces | {document_id}
        joined = [group for group in groups if group & linked]
        groups = [group for group in groups if not group & linked]
        groups.append(linked.union(*joined))
    return groups


def versions_that_apply(
    group: Collection[UUID], facts: Mapping[UUID, VersionFacts], *, as_of: date
) -> frozenset[UUID]:
    """The started versions no other started one replaces; with none started, the first to start.
    Only links and start dates decide: an ARCHIVED or ended version still replaces the older ones.
    Two versions that replace each other (a loop) both stay."""

    def starts(document_id: UUID) -> date:
        return facts[document_id].effective_from or date.min

    started = {document_id for document_id in group if starts(document_id) <= as_of}
    if not started:
        return frozenset({min(group, key=lambda d: (starts(d), len(facts[d].replaces)))})
    replaced = {
        older
        for newer in started
        for older in facts[newer].replaces
        if newer not in facts[older].replaces
    }
    return frozenset(started - replaced)


def versions_that_do_not_apply(
    facts: Mapping[UUID, VersionFacts], *, as_of: date
) -> frozenset[UUID]:
    """Part 4: what the question's retrieval leaves out."""
    return frozenset().union(
        *(group - versions_that_apply(group, facts, as_of=as_of) for group in version_groups(facts))
    )


def missing_versions(
    retrieved: Collection[UUID], facts: Mapping[UUID, VersionFacts], *, as_of: date
) -> frozenset[UUID]:
    """The versions that apply, of each retrieved chain none of whose versions that apply was
    retrieved."""
    missing: set[UUID] = set()
    for group in version_groups(facts):
        applying = versions_that_apply(group, facts, as_of=as_of)
        if group.intersection(retrieved) and not applying.intersection(retrieved):
            missing |= applying
    return frozenset(missing)


def in_their_places(
    hits: Sequence[HybridRetrievalHit],
    found: Sequence[HybridRetrievalHit],
    facts: Mapping[UUID, VersionFacts],
    *,
    as_of: date,
) -> tuple[HybridRetrievalHit, ...]:
    """The hits without the versions that do not apply. The chunks found for a missing version
    take their places in order (scores of two retrievals do not compare); places left over go."""
    applying: set[UUID] = set()
    waiting: dict[UUID, list[HybridRetrievalHit]] = {}
    for group in version_groups(facts):
        chosen = versions_that_apply(group, facts, as_of=as_of)
        applying |= chosen
        queue = [hit for hit in found if hit.document_id in chosen]
        waiting.update(dict.fromkeys(group, queue))
    kept = []
    for hit in hits:
        if hit.document_id not in facts or hit.document_id in applying:
            kept.append(hit)
        elif waiting[hit.document_id]:
            kept.append(waiting[hit.document_id].pop(0))
    return tuple(kept)
