import time
from urllib import response
import requests

from src import data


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