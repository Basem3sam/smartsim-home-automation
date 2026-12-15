"""
Lab 5 - Closures & Decorators, used for time-based jobs.

    python -m core.scheduler
"""

from functools import wraps


def log_activity(func):
    @wraps(func)  # Preserves __name__ and __doc__
    def wrapper(*args, **kwargs):
        print(f"Calling '{func.__name__}' args: {args}, kwargs: {kwargs}")
        result = func(*args, **kwargs)
        print(f"Function '{func.__name__}' returned: {result}")
        return result
    return wrapper


def every(minutes):
    """Function factory: returns a closure that says when a job is due."""
    last_run = None

    def is_due(now):
        nonlocal last_run
        if last_run is None or now - last_run >= minutes:
            last_run = now
            return True
        return False
    return is_due


def create_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count
    return increment


@log_activity
def run_job(name, now):
    return f"{name} ran at minute {now}"


if __name__ == "__main__":
    every_30 = every(30)       # each closure keeps its own last_run
    count_run = create_counter()
    total = 0
    for now in range(0, 91, 15):   # minutes 0, 15, 30, ... 90
        if every_30(now):
            run_job("check_lights", now)
            total = count_run()
    print("jobs run:", total)      # 4: minutes 0, 30, 60, 90
    print(run_job.__name__)    # 'run_job', thanks to @wraps
