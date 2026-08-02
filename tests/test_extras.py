"""The optional extras: filtering, search, pagination, stats and reset."""

from fastapi.testclient import TestClient


def test_filter_by_done_true(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"done": "true"}).json()

    assert [task["id"] for task in tasks] == [1]


def test_filter_by_done_false(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"done": "false"}).json()

    assert [task["id"] for task in tasks] == [2, 3]


def test_search_matches_part_of_a_title(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"search": "CRUD"}).json()

    assert [task["id"] for task in tasks] == [2]


def test_search_ignores_case(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"search": "github"}).json()

    assert [task["id"] for task in tasks] == [3]


def test_search_with_no_matches_returns_an_empty_list(client: TestClient) -> None:
    response = client.get("/tasks", params={"search": "nothing matches this"})

    assert response.status_code == 200
    assert response.json() == []


def test_search_treats_sql_wildcards_as_literal_text(client: TestClient) -> None:
    """`%` is LIKE's "match anything", so an unescaped one matches all 3."""
    client.post("/tasks", json={"title": "Battery at 100% charge"})

    matches = client.get("/tasks", params={"search": "100%"}).json()

    assert [task["title"] for task in matches] == ["Battery at 100% charge"]


def test_limit_caps_the_number_returned(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"limit": 2}).json()

    assert [task["id"] for task in tasks] == [1, 2]


def test_offset_skips_from_the_front(client: TestClient) -> None:
    tasks = client.get("/tasks", params={"limit": 2, "offset": 2}).json()

    assert [task["id"] for task in tasks] == [3]


def test_filters_apply_before_paging(client: TestClient) -> None:
    """?done=false&limit=1 means "the first unfinished task", not
    "the first task, if it happens to be unfinished"."""
    tasks = client.get("/tasks", params={"done": "false", "limit": 1}).json()

    assert [task["id"] for task in tasks] == [2]


def test_limit_below_one_is_rejected(client: TestClient) -> None:
    assert client.get("/tasks", params={"limit": 0}).status_code == 400


def test_negative_offset_is_rejected(client: TestClient) -> None:
    assert client.get("/tasks", params={"offset": -1}).status_code == 400


def test_sort_by_title_is_alphabetical(client: TestClient) -> None:
    titles = [task["title"] for task in client.get("/tasks?sort=title").json()]

    assert titles == sorted(titles)


def test_sort_by_title_ignores_case(client: TestClient) -> None:
    """COLLATE NOCASE, or "apple" would sort after "Zebra"."""
    client.post("/tasks", json={"title": "apple"})
    client.post("/tasks", json={"title": "Banana"})

    titles = [task["title"] for task in client.get("/tasks?sort=title").json()]

    assert titles.index("apple") < titles.index("Banana")


def test_sorting_still_respects_filters_and_paging(client: TestClient) -> None:
    tasks = client.get("/tasks?sort=title&done=false&limit=1").json()

    assert [task["title"] for task in tasks] == ["Build the CRUD API"]


def test_an_unknown_sort_column_is_rejected(client: TestClient) -> None:
    """The guard that keeps client text out of the ORDER BY clause."""
    response = client.get("/tasks?sort=title;DROP TABLE tasks")

    assert response.status_code == 400
    assert client.get("/tasks").status_code == 200, "table still there"


def test_stats_counts_by_state(client: TestClient) -> None:
    assert client.get("/stats").json() == {"total": 3, "done": 1, "open": 2}


def test_stats_follow_the_data(client: TestClient) -> None:
    client.post("/tasks", json={"title": "Extra"})

    assert client.get("/stats").json() == {"total": 4, "done": 1, "open": 3}


def test_reset_restores_the_seed_tasks(client: TestClient) -> None:
    client.delete("/tasks/1")
    client.post("/tasks", json={"title": "Temporary"})

    response = client.post("/reset")

    assert response.status_code == 200
    assert [task["id"] for task in response.json()] == [1, 2, 3]
    assert client.get("/stats").json() == {"total": 3, "done": 1, "open": 2}
