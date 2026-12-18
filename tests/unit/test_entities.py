"""Entities on search results: what callers read back from a search."""

from typing import Any, Dict, List
from unittest.mock import Mock

import pytest

from exa_py import Exa
from exa_py.api import (
    CompanyEntity,
    Entity,
    EntityCompanyProperties,
    EntityDateRange,
    EntityPersonPropertiesEducationHistoryEntry,
    EntityPersonPropertiesInstitutionRef,
    EntityPersonPropertiesNotableWork,
    EntityPersonPropertiesResearch,
    PersonEntity,
    Result,
    UnknownEntity,
)


def search_entities(entities: List[Dict[str, Any]]) -> List[Entity]:
    """The entities `Exa.search` returns for one result carrying `entities`."""
    exa = Exa("test-key")
    exa.request = Mock(
        return_value={"results": [{"url": "https://exa.ai", "id": "doc-1", "entities": entities}]}
    )
    parsed = exa.search("test").results[0].entities
    assert parsed is not None
    return parsed


def search_people(entities: List[Dict[str, Any]]) -> List[PersonEntity]:
    """The entities `Exa.search` returns for one result carrying only person `entities`."""
    parsed = search_entities(entities)
    people = [entity for entity in parsed if isinstance(entity, PersonEntity)]
    assert people == parsed
    return people


class TestParsePersonEntity:
    def test_parses_every_person_property(self):
        entities = search_people(
            [
                {
                    "id": "https://exa.ai/library/person/ada-lovelace",
                    "type": "person",
                    "version": 1,
                    "properties": {
                        "name": "Ada Lovelace",
                        "firstName": "Ada",
                        "lastName": "Lovelace",
                        "location": "London, UK",
                        "workHistory": [
                            {
                                "title": "Analyst",
                                "location": None,
                                "dates": {"from": "1842-01-01", "to": None},
                                "company": {"id": None, "name": "Analytical Engine"},
                            }
                        ],
                        "educationHistory": [
                            {
                                "degree": "Mathematics",
                                "dates": {"from": "1832-01-01", "to": "1835-01-01"},
                                "institution": {
                                    "id": "https://exa.ai/library/organization/university-of-london",
                                    "name": "University of London",
                                },
                            }
                        ],
                        "research": {
                            "worksCount": 3,
                            "citationCount": 120,
                            "hIndex": 2,
                            "firstPublicationYear": 1843,
                            "latestPublicationYear": 1843,
                            "areas": ["Mathematics", "Computing"],
                            "notableWorks": [
                                {
                                    "title": "Notes on the Analytical Engine",
                                    "year": 1843,
                                    "venue": "Scientific Memoirs",
                                    "citationCount": 100,
                                    "doi": None,
                                    "id": None,
                                    "type": "article",
                                }
                            ],
                        },
                    },
                }
            ]
        )

        props = entities[0].properties
        assert props.first_name == "Ada"
        assert props.last_name == "Lovelace"
        assert props.work_history is not None and props.work_history[0].company is not None
        assert props.work_history[0].company.name == "Analytical Engine"
        assert props.education_history == [
            EntityPersonPropertiesEducationHistoryEntry(
                degree="Mathematics",
                dates=EntityDateRange(from_date="1832-01-01", to_date="1835-01-01"),
                institution=EntityPersonPropertiesInstitutionRef(
                    id="https://exa.ai/library/organization/university-of-london",
                    name="University of London",
                ),
            )
        ]
        assert props.research == EntityPersonPropertiesResearch(
            works_count=3,
            citation_count=120,
            h_index=2,
            first_publication_year=1843,
            latest_publication_year=1843,
            areas=["Mathematics", "Computing"],
            notable_works=[
                EntityPersonPropertiesNotableWork(
                    title="Notes on the Analytical Engine",
                    year=1843,
                    venue="Scientific Memoirs",
                    citation_count=100,
                    type="article",
                )
            ],
        )

    def test_parses_person_with_null_and_missing_properties(self):
        entities = search_people(
            [
                {
                    "id": "https://exa.ai/library/person/jane-doe",
                    "type": "person",
                    "version": 1,
                    "properties": {
                        "name": "Jane Doe",
                        "educationHistory": [
                            {"degree": None, "dates": None, "institution": None}
                        ],
                        "research": None,
                    },
                }
            ]
        )

        props = entities[0].properties
        assert props.first_name is None
        assert props.education_history == [EntityPersonPropertiesEducationHistoryEntry()]
        assert props.research is None

    def test_keeps_empty_lists_apart_from_missing_ones(self):
        entities = search_people(
            [
                {
                    "id": "https://exa.ai/library/person/jane-doe",
                    "type": "person",
                    "version": 1,
                    "properties": {
                        "name": "Jane Doe",
                        "workHistory": [],
                        "educationHistory": [],
                        "research": {"areas": [], "notableWorks": []},
                    },
                },
                {
                    "id": "https://exa.ai/library/person/john-doe",
                    "type": "person",
                    "version": 1,
                    "properties": {"name": "John Doe", "research": {}},
                },
            ]
        )

        empty, missing = entities[0].properties, entities[1].properties
        assert empty.work_history == []
        assert empty.education_history == []
        assert empty.research == EntityPersonPropertiesResearch(areas=[], notable_works=[])
        assert missing.work_history is None
        assert missing.education_history is None
        assert missing.research is None


class TestParseEntityTypes:
    @pytest.mark.parametrize(
        "entity",
        [
            {
                "id": "https://exa.ai/library/publication/attention",
                "type": "publication",
                "version": 1,
                "properties": {
                    "title": "Attention Is All You Need",
                    "year": 2017,
                    "citationCount": 100000,
                    "authors": [{"name": "Ashish Vaswani"}],
                },
            },
            {
                "id": "https://exa.ai/library/product/widget",
                "type": "product",
                "version": 2,
                "properties": {"name": "Widget", "offers": [{"price": 9.99}]},
            },
            {
                "id": "future-1",
                "type": "type_added_after_this_release",
                "version": 1,
                "properties": {},
            },
        ],
        ids=lambda entity: entity["type"],
    )
    def test_keeps_entity_types_without_a_dataclass(self, entity):
        assert search_entities([entity]) == [
            UnknownEntity(
                id=entity["id"],
                type=entity["type"],
                version=entity["version"],
                properties=entity["properties"],
            )
        ]

    def test_company_and_person_still_parse_into_their_dataclasses(self):
        entities = search_entities(
            [
                {
                    "id": "https://exa.ai/library/organization/exa",
                    "type": "company",
                    "version": 1,
                    "properties": {"name": "Exa"},
                },
                {
                    "id": "https://exa.ai/library/publication/attention",
                    "type": "publication",
                    "version": 1,
                    "properties": {"title": "Attention Is All You Need"},
                },
                {
                    "id": "https://exa.ai/library/person/ada-lovelace",
                    "type": "person",
                    "version": 1,
                    "properties": {"name": "Ada Lovelace"},
                },
            ]
        )

        company, publication, person = entities
        assert isinstance(company, CompanyEntity)
        assert company.properties.name == "Exa"
        assert isinstance(publication, UnknownEntity)
        assert publication.type == "publication"
        assert isinstance(person, PersonEntity)
        assert person.properties.name == "Ada Lovelace"


class TestResultStr:
    def test_result_str_includes_entities(self):
        entities = [
            CompanyEntity(
                id="exa-id",
                type="company",
                version=1,
                properties=EntityCompanyProperties(name="Exa"),
            )
        ]
        result = Result(
            url="https://exa.ai",
            id="doc-123",
            entities=entities,
        )
        result_str = str(result)
        assert "Entities:" in result_str
        assert "[company] Exa" in result_str

    def test_result_str_includes_entities_without_a_dataclass(self):
        entities = [
            UnknownEntity(
                id="https://exa.ai/library/product/widget",
                type="product",
                version=1,
                properties={"name": "Widget"},
            ),
            UnknownEntity(
                id="https://exa.ai/library/publication/attention",
                type="publication",
                version=1,
                properties={"title": "Attention Is All You Need"},
            ),
        ]
        result_str = str(Result(url="https://exa.ai", id="doc-789", entities=entities))
        assert "[product] Widget" in result_str
        assert "[publication] https://exa.ai/library/publication/attention" in result_str

    def test_result_str_without_entities(self):
        result = Result(
            url="https://example.com",
            id="doc-456",
        )
        result_str = str(result)
        assert "Entities:" not in result_str
