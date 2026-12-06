from src.task_lifecycle.use_cases.interfaces import Task, TaskRepository


class TaskUseCases:
    def __init__(self, task_repository: TaskRepository):
        self.task_repository = task_repository

    def get_tasks(self) -> list[Task]:
        """Retrieve a list of tasks"""
        return self.task_repository.get_tasks()

    def create_task(self, task: Task) -> Task:
        """Create a new task"""
        return self.task_repository.create_task(task)

    def update_task(self, task: Task) -> Task:
        """Update an existing task"""
        return self.task_repository.update_task(task)

    def delete_task(self, task_id: int) -> None:
        """Delete a task"""
        self.task_repository.delete_task(task_id)
