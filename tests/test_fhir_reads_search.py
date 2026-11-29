import httpx
import pytest

from medauth.fhir.client import FHIRClient
from medauth.fhir.errors import FHIRPaginationLimitError


def test_read_resource_requests_expected_path_and_returns_json():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(
            200,
            json={
                "resourceType": "Patient",
                "id": "synthetic-001",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        patient = client.read_resource("Patient", "synthetic-001")

    assert len(requests_seen) == 1
    assert requests_seen[0].method == "GET"
    assert requests_seen[0].url.path == "/Patient/synthetic-001"
    assert patient == {
        "resourceType": "Patient",
        "id": "synthetic-001",
    }


def test_search_requests_query_params_and_returns_bundle():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": [
                    {
                        "resource": {
                            "resourceType": "Patient",
                            "id": "synthetic-001",
                        }
                    }
                ],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        bundle = client.search(
            "Patient",
            params={"gender": "female"},
        )

    assert len(requests_seen) == 1
    assert requests_seen[0].method == "GET"
    assert requests_seen[0].url.path == "/Patient"
    assert requests_seen[0].url.params["gender"] == "female"
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "searchset"
    assert bundle["entry"][0]["resource"]["id"] == "synthetic-001"


def test_search_rejects_non_bundle_response():
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "resourceType": "Patient",
                "id": "synthetic-001",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        with pytest.raises(
            ValueError,
            match="FHIR search response must be a Bundle",
        ):
            client.search("Patient")


def test_search_rejects_bundle_with_wrong_type():
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "transaction",
                "entry": [],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        with pytest.raises(
            ValueError,
            match="FHIR search Bundle must have type 'searchset'",
        ):
            client.search("Patient")

def test_extract_resources_returns_resources_from_bundle():
    bundle = {
        "resourceType": "Bundle",
        "type": "searchset",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "synthetic-001",
                }
            },
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "synthetic-002",
                }
            },
        ],
    }

    resources = FHIRClient.extract_resources(bundle)

    assert len(resources) == 2
    assert resources[0]["id"] == "synthetic-001"
    assert resources[1]["id"] == "synthetic-002"

def test_search_all_follows_next_link_and_collects_resources():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)

        if request.url.params.get("page") == "2":
            return httpx.Response(
                200,
                json={
                    "resourceType": "Bundle",
                    "type": "searchset",
                    "entry": [
                        {
                            "resource": {
                                "resourceType": "Patient",
                                "id": "synthetic-002",
                            }
                        }
                    ],
                },
            )

        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "link": [
                    {
                        "relation": "next",
                        "url": "https://fhir.example.test/Patient?page=2",
                    }
                ],
                "entry": [
                    {
                        "resource": {
                            "resourceType": "Patient",
                            "id": "synthetic-001",
                        }
                    }
                ],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        resources = client.search_all(
            "Patient",
            params={"gender": "female"},
            max_pages=2,
        )

    assert len(requests_seen) == 2
    assert resources == [
        {"resourceType": "Patient", "id": "synthetic-001"},
        {"resourceType": "Patient", "id": "synthetic-002"},
    ]

def test_search_all_rejects_external_next_link():
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "link": [
                    {
                        "relation": "next",
                        "url": "https://evil.example.com/Patient?page=2",
                    }
                ],
                "entry": [],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        with pytest.raises(ValueError, match="external pagination"):
            client.search_all("Patient", max_pages=2)


@pytest.mark.parametrize("max_pages", [1, 2])
def test_search_all_reports_incomplete_results_at_page_limit(max_pages):
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)

        page = request.url.params.get("page", "1")

        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "link": [
                    {
                        "relation": "next",
                        "url": f"https://fhir.example.test/Patient?page={int(page) + 1}",
                    }
                ],
                "entry": [
                    {
                        "resource": {
                            "resourceType": "Patient",
                            "id": f"synthetic-{page}",
                        }
                    }
                ],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        with pytest.raises(FHIRPaginationLimitError, match="FHIR search is incomplete") as caught:
            client.search_all("Patient", max_pages=max_pages)

    assert caught.value.max_pages == max_pages
    assert len(requests_seen) == max_pages


def test_search_all_rejects_next_link_without_a_url():
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "link": [{"relation": "next"}],
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        with pytest.raises(ValueError, match="FHIR next-page link must have a URL"):
            client.search_all("Patient", max_pages=2)

def test_search_encodes_fhir_token_system_and_code():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)

        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": [],
            },
        )

    token = "http://example.org/system|12345"

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        client.search(
            "Patient",
            params={"identifier": token},
        )

    assert len(requests_seen) == 1
    assert requests_seen[0].url.path == "/Patient"
    assert requests_seen[0].url.params["identifier"] == token
    assert "identifier=http%3A%2F%2Fexample.org%2Fsystem%7C12345" in str(
        requests_seen[0].url
    )

def test_get_does_not_follow_cross_origin_redirect():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)

        return httpx.Response(
            302,
            headers={
                "Location": "https://evil.example.com/Patient/123",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        response = client.get("/Patient/123")

    assert response.status_code == 302
    assert len(requests_seen) == 1


def test_fhir_client_adds_bearer_token_when_configured():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(
            200,
            json={
                "resourceType": "Patient",
                "id": "synthetic-patient-001",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        bearer_token="test-token-123",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        response = client.get("/Patient/synthetic-patient-001")

    assert response.status_code == 200
    assert len(requests_seen) == 1
    assert requests_seen[0].headers["Authorization"] == "Bearer test-token-123"


def test_fhir_client_does_not_add_authorization_without_bearer_token():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(
            200,
            json={
                "resourceType": "Patient",
                "id": "synthetic-patient-001",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        response = client.get("/Patient/synthetic-patient-001")

    assert response.status_code == 200
    assert len(requests_seen) == 1
    assert "Authorization" not in requests_seen[0].headers


def test_fhir_client_does_not_follow_redirect_with_bearer_token():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)

        return httpx.Response(
            302,
            headers={
                "Location": "https://evil.example.com/Patient/123",
            },
        )

    with FHIRClient(
        "https://fhir.example.test",
        bearer_token="secret-test-token",
        transport=httpx.MockTransport(mock_handler),
    ) as client:
        response = client.get("/Patient/123")

    assert response.status_code == 302
    assert len(requests_seen) == 1
    assert requests_seen[0].headers["Authorization"] == (
        "Bearer secret-test-token"
    )
