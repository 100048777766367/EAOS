class EAOSAutonomousSWEAgent:
    def __init__(self):
        self.cycle = 1
        self.total_cycles = 3
        self.goal = "/goal"

    def plan(self):
        if self.cycle <= self.total_cycles:
            print(f"Cycle {self.cycle}/{self.total_cycles}: Planning for {self.goal}")
            self.cycle += 1
        else:
            print("All cycles completed.")

    def execute(self):
        self.plan()


if __name__ == "__main__":
    agent = EAOSAutonomousSWEAgent()
    agent.execute()
