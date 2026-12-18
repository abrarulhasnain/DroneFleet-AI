"""API tests for the AI Lab endpoints under /api/ai."""
from fastapi.testclient import TestClient

from main import app


def test_ai_hillclimb_endpoint():
    with TestClient(app) as client:
        res = client.post("/api/ai/hillclimb", json={"max_iterations": 50, "seed": 42})
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["feasible"] is True
        assert data["objective_after"] <= data["objective_before"]
        assert isinstance(data["history"], list)
        assert len(data["history"]) >= 1
        assert isinstance(data["assignments"], list)


def test_ai_genetic_endpoint():
    with TestClient(app) as client:
        res = client.post(
            "/api/ai/genetic",
            json={
                "population_size": 30,
                "generations": 30,
                "mutation_rate": 0.1,
                "seed": 42,
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["feasible"] is True
        assert len(data["history"]) == 30
        assert "best_fitness" in data["history"][0]
        assert "avg_fitness" in data["history"][0]


def test_ai_optimizers_compare_endpoint():
    with TestClient(app) as client:
        res = client.get(
            "/api/ai/optimizers/compare",
            params={"population_size": 25, "generations": 25, "mutation_rate": 0.1, "seed": 42},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        rows = data["results"]
        assert len(rows) == 3
        names = [r["algorithm"] for r in rows]
        assert names == ["CSP + Backtracking", "Hill Climbing", "Genetic Algorithm"]
        for row in rows:
            assert "cost" in row
            assert "feasible" in row
            assert "deliveries_completed" in row
            assert "runtime_ms" in row
