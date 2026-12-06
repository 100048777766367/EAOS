from .agent import EAOSAutonomousSWEAgent
from .utils import validate_cycle, validate_goal


def main():
    agent = EAOSAutonomousSWEAgent()
    validate_cycle(agent.cycle, agent.total_cycles)
    validate_goal(agent.goal)
    agent.run()


if __name__ == "__main__":
    main()
