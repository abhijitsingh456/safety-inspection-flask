import io
import json

OBSERVATION = {
    "inspectionDate": "2025-05-01",
    "category": "GENERAL INSPECTION",
    "department": "BF",
    "location": "CH-4",
    "observation": "Dust accumulation",
    "complianceStatus": "NOT COMPLIED",
    "toBeIncludedInDispatcher": "YES",
}


def multipart(observation=OBSERVATION, as_blob=True, **photos):
    body = json.dumps(observation)
    data = {}
    if as_blob:
        # what the browser FormData + Blob sends
        data["observation"] = (io.BytesIO(body.encode()), "blob", "application/json")
    else:
        data["observation"] = body
    for name, files in photos.items():
        data[name] = [(io.BytesIO(b"img"), fn) for fn in files]
    return data


def post(client, **kw):
    return client.post("/api/v1/inspection/", data=multipart(**kw), content_type="multipart/form-data")


def test_create_returns_201_with_camel_case_body(client, uploads):
    r = post(client, inspection_photos=["p1.jpg", "p2.jpg"], complied_photos=["c1.jpg"])
    assert r.status_code == 201
    body = r.get_json()
    assert body["department"] == "BF"
    assert body["inspectionDate"] == "2025-05-01"
    assert body["observationPhotoUrl"] == [
        "https://res.cloudinary.com/demo/p1.jpg", "https://res.cloudinary.com/demo/p2.jpg"]
    assert body["compliedPhotoUrl"] == ["https://res.cloudinary.com/demo/c1.jpg"]
    assert body["createdAt"].endswith("Z")
    assert list(body) == [
        "observationId", "userId", "inspectionDate", "category", "department", "subDepartment",
        "location", "observation", "complianceStatus", "targetDate", "discussedWith",
        "observationPhotoUrl", "compliedPhotoUrl", "photoUploadStatus",
        "toBeIncludedInDispatcher", "recommendations", "createdAt", "updatedAt"]


def test_create_accepts_plain_form_field(client, uploads):
    r = post(client, as_blob=False)
    assert r.status_code == 201


def test_duplicate_returns_409(client, uploads):
    post(client)
    r = post(client)
    assert r.status_code == 409
    body = r.get_json()
    assert body["message"] == "Observation already exists"
    assert body["error"] == "Conflict"
    assert body["path"] == "/api/v1/inspection/"


def test_missing_required_field_returns_400(client, uploads):
    obs = dict(OBSERVATION, department="  ")
    obs.pop("inspectionDate")
    r = post(client, observation=obs)
    assert r.status_code == 400
    assert "department" in r.get_json()["message"]
    assert "inspectionDate" in r.get_json()["message"]


def test_update(client, uploads):
    oid = post(client).get_json()["observationId"]
    r = client.put(f"/api/v1/inspection/{oid}",
                   data=multipart(observation=dict(OBSERVATION, location="CH-9")),
                   content_type="multipart/form-data")
    assert r.status_code == 201
    assert r.get_json()["location"] == "CH-9"


def test_update_unknown_id_returns_404(client, uploads):
    r = client.put("/api/v1/inspection/1b4e28ba-2fa1-11d2-883f-0016d3cca427",
                   data=multipart(), content_type="multipart/form-data")
    assert r.status_code == 404
    assert r.get_json()["message"] == "Observation Not Found"


def test_search_with_repeated_and_comma_params(client, uploads):
    post(client)
    post(client, observation=dict(OBSERVATION, department="GU", observation="other"))
    post(client, observation=dict(OBSERVATION, department="CED", observation="third"))

    r = client.get("/api/v1/inspection/?department=BF&department=GU")
    assert r.status_code == 200
    body = r.get_json()
    assert list(body) == ["content", "page"]
    assert body["page"]["totalElements"] == 2

    assert client.get("/api/v1/inspection?department=BF,CED").get_json()["page"]["totalElements"] == 2
    assert client.get("/api/v1/inspection/?department=").get_json()["page"]["totalElements"] == 3


def test_search_bad_date_returns_400(client):
    assert client.get("/api/v1/inspection/?inspectionStartDate=nope").status_code == 400


def test_unknown_route_returns_404_json(client):
    r = client.get("/wp-login.php")
    assert r.status_code == 404
    assert r.get_json()["message"] == "Resource not found"


def test_cors_allows_frontend_origin(client):
    r = client.options("/api/v1/inspection/", headers={
        "Origin": "https://www.sailbslsafety.in",
        "Access-Control-Request-Method": "PUT",
    })
    assert r.headers["Access-Control-Allow-Origin"] == "https://www.sailbslsafety.in"
    r = client.get("/api/v1/inspection/", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in r.headers
