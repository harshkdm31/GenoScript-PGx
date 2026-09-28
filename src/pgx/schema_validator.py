from __future__ import annotations

from typing import Any


class ClinPGxSchemaValidator:
    """
    Inspects ClinPGx API responses without transforming or inferring
    pharmacogenomic meaning.

    This class is intentionally conservative:
    - It identifies the response/object type.
    - It reports important fields that are present.
    - It reports important fields that are missing.
    - It does not infer phenotype, drug, or clinical recommendation.
    """

    def inspect(self, response: Any) -> dict[str, Any]:
        """Inspect a ClinPGx response and return a validation report."""

        if isinstance(response, list):
            return self._inspect_list_response(response)

        if isinstance(response, dict):
            return self._inspect_dict_response(response)

        return {
            "valid_structure": False,
            "response_type": type(response).__name__,
            "message": "Unsupported response type.",
        }

    def _inspect_dict_response(self, response: dict[str, Any]) -> dict[str, Any]:
        data = response.get("data")

        if data is None:
            return {
                "valid_structure": False,
                "response_type": "dict",
                "status": response.get("status"),
                "message": "Dictionary response does not contain a 'data' field.",
            }

        if isinstance(data, list):
            objects = data
        else:
            objects = [data]

        reports = [self._inspect_object(obj) for obj in objects]

        return {
            "valid_structure": True,
            "response_type": "dict",
            "status": response.get("status"),
            "object_count": len(objects),
            "objects": reports,
        }

    def _inspect_list_response(self, response: list[Any]) -> dict[str, Any]:
        reports = [self._inspect_object(obj) for obj in response]

        return {
            "valid_structure": True,
            "response_type": "list",
            "object_count": len(response),
            "objects": reports,
        }

    def _inspect_object(self, obj: Any) -> dict[str, Any]:
        if not isinstance(obj, dict):
            return {
                "valid_object": False,
                "object_type": type(obj).__name__,
            }

        object_class = obj.get("objCls")

        report = {
            "valid_object": True,
            "object_class": object_class,
            "id": obj.get("id"),
            "accession_id": obj.get("accessionId"),
            "present_fields": sorted(obj.keys()),
        }

        if object_class == "Variant Drug Annotation":
            report["schema"] = self._inspect_variant_annotation(obj)

        elif object_class == "Variant Functional Assay Annotation":
            report["schema"] = self._inspect_variant_annotation(obj)

        elif object_class == "Guideline Annotation":
            report["schema"] = self._inspect_guideline_annotation(obj)

        elif object_class == "Data Annotation":
            report["schema"] = self._inspect_data_annotation(obj)

        elif object_class is None and "type" in obj:
            report["schema"] = self._inspect_data_annotation(obj)

        else:
            report["schema"] = {
                "message": "Object class not explicitly mapped yet."
            }

        return report

    def _inspect_variant_annotation(self, obj: dict[str, Any]) -> dict[str, Any]:
        location = obj.get("location") or {}
        genes = location.get("genes") or []
        variant = location.get("variant") or {}

        return {
            "required_fields": {
                "objCls": self._present(obj, "objCls"),
                "geneSymbol": self._present(obj, "geneSymbol"),
                "alleleGenotype": self._present(obj, "alleleGenotype"),
                "location.rsid": self._present(location, "rsid"),
                "phenotypeCategories": self._present(
                    obj, "phenotypeCategories"
                ),
                "polarity.term": self._present_nested(
                    obj, ["polarity", "term"]
                ),
                "sentence": self._present(obj, "sentence"),
                "significance.term": self._present_nested(
                    obj, ["significance", "term"]
                ),
                "literature": self._present(obj, "literature"),
            },
            "optional_or_contextual_fields": {
                "comparison": self._present(obj, "comparison"),
                "score": self._present(obj, "score"),
                "populationTerm.term": self._present_nested(
                    obj, ["populationTerm", "term"]
                ),
                "metabolizers1": self._present(obj, "metabolizers1"),
                "metabolizers2": self._present(obj, "metabolizers2"),
            },
            "gene_records_found": len(genes),
            "gene_symbols": [
                gene.get("symbol")
                for gene in genes
                if isinstance(gene, dict)
            ],
            "variant_id": variant.get("id"),
            "variant_symbol": variant.get("symbol"),
        }

    def _inspect_guideline_annotation(self, obj: dict[str, Any]) -> dict[str, Any]:
        return {
            "required_fields": {
                "objCls": self._present(obj, "objCls"),
                "id": self._present(obj, "id"),
                "name": self._present(obj, "name"),
            },
            "optional_fields": {
                "crossReferences": self._present(obj, "crossReferences"),
            },
            "message": (
                "This object identifies a guideline annotation. "
                "The current response does not necessarily contain "
                "the complete clinical recommendation."
            ),
        }

    def _inspect_data_annotation(self, obj: dict[str, Any]) -> dict[str, Any]:
        return {
            "required_fields": {
                "id": self._present(obj, "id"),
                "type": self._present(obj, "type"),
            }
        }

    @staticmethod
    def _present(obj: dict[str, Any], field: str) -> bool:
        return field in obj and obj[field] is not None

    @staticmethod
    def _present_nested(obj: dict[str, Any], path: list[str]) -> bool:
        current: Any = obj

        for field in path:
            if not isinstance(current, dict) or field not in current:
                return False

            current = current[field]

        return current is not None