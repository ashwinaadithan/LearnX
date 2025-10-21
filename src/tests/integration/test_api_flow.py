import pytest


@pytest.mark.asyncio
async def test_complete_learning_flow(client):
    """Test complete user journey."""
    # Register
    response = await client.post(
        "/auth/register",
        json={
            "username": "newuser",
            "password": "Test1234!",
            "topic": "Python Programming",
            "days": 7,
            "minutes_per_day": 30
        }
    )
    assert response.status_code == 201
    data = response.json()
    token = data["token"]
    user_id = data["user_id"]
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create plan
    response = await client.post(
        "/agent/planner/invoke",
        json={"user_id": user_id, "force": False},
        headers=headers
    )
    assert response.status_code in [200, 202]
    
    # Get plan
    response = await client.get(f"/plan/{user_id}", headers=headers)
    assert response.status_code == 200
    plan = response.json()["plan"]
    assert len(plan["nodes"]) > 0
