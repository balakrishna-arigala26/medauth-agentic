
import httpx
import pytest

from medauth.fhir.client import FHIRClient, FHIR_JSON


def test_client_sets_fhir_accept_header_timeouts_and_closes():
    requests_seen = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(
            200,
            json={"resourceType": "Patient", "id": "synthetic-001"},
        )

    transport = httpx.MockTransport(mock_handler)

    with FHIRClient(
        "https://fhir.example.test/",
        connect_timeout=2.0,
        read_timeout=7.0,
        write_timeout=8.0,
        pool_timeout=3.0,
        transport=transport,
    ) as client:
        response = client.get("/Patient/synthetic-001")

        assert client.base_url == "https://fhir.example.test"
        assert client._client.timeout.connect == 2.0
        assert client._client.timeout.read == 7.0
        assert client._client.timeout.write == 8.0
        assert client._client.timeout.pool == 3.0
        assert response.status_code == 200
        assert requests_seen[0].headers["accept"] == FHIR_JSON
        assert response.json()["resourceType"] == "Patient"

    assert client._client.is_closed


def test_get_retries_transient_status_and_honors_retry_after():
    sleeps = []
    request_count = 0

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1

        if request_count == 1:
            return httpx.Response(
                503,
                headers={"Retry-After": "2"},
            )

        return httpx.Response(
            200,
            json={"resourceType": "Patient", "id": "synthetic-001"},
        )

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
        sleep_fn=sleeps.append,
        random_fn=lambda: 0.0,
        max_retry_delay=5.0,
    ) as client:
        response = client.get("/Patient/synthetic-001")

    assert response.status_code == 200
    assert request_count == 2
    assert sleeps == [2.0]


def test_get_retries_network_timeout():
    sleeps = []
    request_count = 0

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1

        if request_count == 1:
            raise httpx.ReadTimeout("Simulated timeout", request=request)

        return httpx.Response(200, json={"resourceType": "Patient"})

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
        sleep_fn=sleeps.append,
        random_fn=lambda: 0.0,
        base_retry_delay=1.0,
    ) as client:
        response = client.get("/Patient/synthetic-001")

    assert response.status_code == 200
    assert request_count == 2
    assert sleeps == [1.0]


def test_get_stops_after_max_attempts_and_caps_delay():
    sleeps = []
    request_count = 0

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(503)

    with FHIRClient(
        "https://fhir.example.test",
        transport=httpx.MockTransport(mock_handler),
        max_attempts=3,
        base_retry_delay=2.0,
        max_retry_delay=3.0,
        sleep_fn=sleeps.append,
        random_fn=lambda: 0.0,
    ) as client:
        response = client.get("/Patient/synthetic-001")

    assert response.status_code == 503
    assert request_count == 3
    assert sleeps == [2.0, 3.0]


def test_max_attempts_must_be_at_least_one():
    with pytest.raises(ValueError, match="max_attempts must be at least 1"):
        FHIRClient("https://fhir.example.test", max_attempts=0)
