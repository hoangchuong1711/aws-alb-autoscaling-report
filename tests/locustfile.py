from locust import HttpUser, task, between

class HAWebUser(HttpUser):
    wait_time = between(0.5, 1.0)

    @task
    def work(self):
        with self.client.get("/work", timeout=10, catch_response=True) as response:
            if response.status_code != 200 or response.text.strip() != "ok":
                response.failure(f"Unexpected /work response: HTTP {response.status_code}")
