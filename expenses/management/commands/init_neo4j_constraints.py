from django.core.management.base import BaseCommand

from expenses.neo4j_client import session


class Command(BaseCommand):
    help = "Create uniqueness constraints for Folk, Event, Expense (idempotent)."

    def handle(self, *args, **options):
        statements = [
            """
            CREATE CONSTRAINT folk_folk_id IF NOT EXISTS
            FOR (n:Folk) REQUIRE n.folk_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT event_event_id IF NOT EXISTS
            FOR (n:Event) REQUIRE n.event_id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT expense_expense_id IF NOT EXISTS
            FOR (n:Expense) REQUIRE n.expense_id IS UNIQUE
            """,
        ]
        with session() as sess:
            for stmt in statements:
                sess.run(stmt)
        self.stdout.write(self.style.SUCCESS("Neo4j constraints ensured."))
