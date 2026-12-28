import os
import tempfile

# Set before the gateway is imported, because it reads these when it starts.
# Set TEST_DATABASE_URL to run the same tests on PostgreSQL.
folder = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{folder}/test.db")
os.environ["SUPPORT_AGENT_KEY"] = "test-support-key"
os.environ["FINANCE_AGENT_KEY"] = "test-finance-key"
os.environ["REVIEWER_KEY"] = "test-reviewer-key"
