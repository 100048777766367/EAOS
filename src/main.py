from src.task_lifecycle.infrastructure import DatabaseTaskRepository
from src.task_lifecycle.interfaces import Task, TaskInterface
from src.task_lifecycle.use_cases import TaskUseCases


def main() -> None:
    # Create a database session
    db_session = None  # Replace with your database session

    # Create a task repository
    task_repository = DatabaseTaskRepository(db_session)

    # Create a task use case
    task_use_case = TaskUseCases(task_repository)

    # Create a task interface
    _task_interface = TaskInterface()
    _ = _task_interface

    # Create a new task
    task = Task(id=1, name="New Task", status="pending")
    task_use_case.create_task(task)

    # Get all tasks
    tasks = task_use_case.get_tasks()
    print(tasks)

    # Update a task
    task.status = "in_progress"
    task_use_case.update_task(task)

    # Delete a task
    task_use_case.delete_task(1)

if __name__ == "__main__":
    main()
