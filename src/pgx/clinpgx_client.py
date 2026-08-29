import time
from urllib import response
import requests

from src import data
from src.pgx import annotations

class ClinPGxClient:
    """
    Client for retrieving pharmacogenomic data from the ClinPGx REST API.
    """

    BASE_URL = "https://api.clinpgx.org/v1/data"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json"
        })

    def _get(self, endpoint, params=None):
        """
        Send a GET request to ClinPGx.

        A delay is included to respect the ClinPGx limit
        of no more than 2 requests per second.
        """

        time.sleep(0.5)

        url = f"{self.BASE_URL}/{endpoint}"

        response = self.session.get(
            url,
            params=params,
            timeout=15
        )

        if response.status_code == 404:
            return {
                "data": [],
                "status": "not_found"
            }

        response.raise_for_status()

        return response.json()

    def get_gene(self, symbol):
        """
        Retrieve minimal ClinPGx information for a gene symbol.
        """

        params = {
            "symbol": symbol,
            "view": "min"
        }

        return self._get("gene", params=params)

    def get_gene_record(self, symbol):
        """
        Retrieve and normalize basic gene information
        from ClinPGx.
        """

        response = self.get_gene(symbol)

        data = response.get("data", [])

        if not data:
            return None

        gene = data[0]

        return {
            "clinpgx_id": gene.get("id"),
            "symbol": gene.get("symbol"),
            "name": gene.get("name"),
            "object_class": gene.get("objCls")
        }

    def get_drug(self, name):
        """
        Retrieve a drug/chemical record from ClinPGx by name.
        """

        params = {
            "name": name,
            "view": "min"
        }

        return self._get("chemical", params=params)

    def get_drug_record(self, name):
        """
        Retrieve and normalize basic drug information
        from ClinPGx.
        """

        response = self.get_drug(name)

        data = response.get("data", [])

        if not data:
            return None

        drug = data[0]

        return {
            "clinpgx_id": drug.get("id"),
            "name": drug.get("name"),
            "symbol": drug.get("symbol"),
            "object_class": drug.get("objCls")
        }

    def get_variant(self, symbol):
        """
        Retrieve a variant record from ClinPGx by variant symbol,
        typically a dbSNP RSID such as rs7089580.
        """

        params = {
            "symbol": symbol,
            "view": "min"
        }

        return self._get("variant/", params=params)

    def get_variant_record(self, symbol):
        """
        Retrieve and normalize basic variant information
        from ClinPGx.
        """

        response = self.get_variant(symbol)

        data = response.get("data", [])

        if not data:
            return None

        variant = data[0]

        return {
            "clinpgx_id": variant.get("id"),
            "symbol": variant.get("symbol"),
            "name": variant.get("name"),
            "object_class": variant.get("objCls")
        }

    def get_summary_annotations(
        self,
        gene_symbol=None,
        chemical_name=None,
        chemical_accession_id=None,
        variant_fingerprint=None,
        evidence_level=None,
        view="min",
    ):
        params = {}

        if gene_symbol:
            params["location.genes.symbol"] = gene_symbol

        if chemical_name:
            params["relatedChemicals.name"] = chemical_name

        if chemical_accession_id:
            params["relatedChemicals.accessionId"] = chemical_accession_id

        if variant_fingerprint:
            params["location.fingerprint"] = variant_fingerprint

        if evidence_level:
            params["levelOfEvidence.term"] = evidence_level

        if view:
            params["view"] = view

        return self._get("summaryAnnotation", params=params)

    def get_variant_annotations(
        self,
        gene_symbol=None,
        variant_fingerprint=None,
        view="min"
    ):
        """
        Retrieve ClinPGx variant annotations using
        gene symbol and variant fingerprint (usually RSID).
        """

        params = {}

        if gene_symbol:
            params["location.genes.symbol"] = gene_symbol

        if variant_fingerprint:
            params["location.fingerprint"] = variant_fingerprint

        if view:
            params["view"] = view

        return self._get("variantAnnotation", params=params)

    def get_variant_annotation_records(
        self,
        gene_symbol=None,
        variant_fingerprint=None,
        view="min"
    ):
        """
        Retrieve and normalize ClinPGx variant annotations.
        """

        response = self.get_variant_annotations(
            gene_symbol=gene_symbol,
            variant_fingerprint=variant_fingerprint,
            view=view
        )

        annotations = response.get("data", [])

        records = []

        for annotation in annotations:
            location = annotation.get("location", {})
            genes = location.get("genes", [])

            gene = genes[0] if genes else {}

            phenotype_categories = annotation.get(
                "phenotypeCategories", []
            )

            phenotype_terms = [
                item.get("term")
                for item in phenotype_categories
                if item.get("term")
            ]

            polarity = annotation.get("polarity", {})

            significance = annotation.get(
                "significance", {}
            )

            literature = annotation.get(
                "literature", {}
            )

            records.append({
                "clinpgx_id": annotation.get("accessionId"),
                "gene": annotation.get(
                    "geneSymbol"
                ) or gene.get("symbol"),
                "variant": location.get(
                    "rsid"
                ) or location.get("displayName"),
                "genotype": annotation.get(
                    "alleleGenotype"
                ),
                "comparison": annotation.get(
                    "comparison"
                ),
                "annotation_type": annotation.get(
                    "objCls"
                ),
                "phenotype_categories": phenotype_terms,
                "polarity": polarity.get(
                    "term"
                ),
                "associated": annotation.get(
                    "isAssociated"
                ),
                "clinical_significance": significance.get(
                    "term"
                ),
                "evidence_score": annotation.get(
                    "score"
                ),
                "sentence": annotation.get(
                    "sentence"
                ),
                "literature_title": literature.get(
                    "title"
                )
            })

        return records

    def get_guideline_annotations(
        self,
        gene_accession_id=None,
        chemical_accession_id=None,
        source=None,
        view="min"
    ):
        params = {
            "relatedGenes.accessionId": gene_accession_id,
            "relatedChemicals.accessionId": chemical_accession_id,
            "source": source,
            "view": view
        }

        params = {key: value for key, value in params.items() if value is not None}

        return self._get("guidelineAnnotation", params=params)
    