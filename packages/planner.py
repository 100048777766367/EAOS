class Planner:
    def __init__(self, goal: str, cycle: int, total_cycles: int):
        """
        Initialize the planner with a goal, current cycle, and total cycles.

        Args:
        - goal (str): The user's goal.
        - cycle (int): The current cycle.
        - total_cycles (int): The total number of cycles.
        """
        self.goal = goal
        self.cycle = cycle
        self.total_cycles = total_cycles

    def get_progress(self) -> float:
        """
        Calculate the progress as a fraction of the total cycles.

        Returns:
        - float: The progress as a fraction.
        """
        return self.cycle / self.total_cycles

    def get_remaining_cycles(self) -> int:
        """
        Calculate the number of remaining cycles.

        Returns:
        - int: The number of remaining cycles.
        """
        return self.total_cycles - self.cycle


def main():
    goal = "/goal"
    cycle = 1
    total_cycles = 3

    planner = Planner(goal, cycle, total_cycles)
    progress = planner.get_progress()
    remaining_cycles = planner.get_remaining_cycles()

    print(f"Goal: {planner.goal}")
    print(f"Cycle: {planner.cycle}/{planner.total_cycles}")
    print(f"Progress: {progress:.2%}")
    print(f"Remaining Cycles: {remaining_cycles}")


if __name__ == "__main__":
    main()
