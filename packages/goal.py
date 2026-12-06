class Goal:
    def __init__(self, target: str):
        """
        Initialize the Goal class.

        Args:
        target (str): The target goal.
        """
        self.target = target

    def achieve(self):
        """
        Achieve the target goal.
        """
        print(f"Achieving goal: {self.target}")


def main():
    # Create a new goal
    goal = Goal("/goal")

    # Achieve the goal
    goal.achieve()


if __name__ == "__main__":
    main()
