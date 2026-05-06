import logging
import time

logger = logging.getLogger(__name__)

# The three states the breaker can be in.
# Think of it like a light switch with three positions.
CLOSED    = "closed"     # Normal — calls pass through
OPEN      = "open"       # Broken — calls are blocked immediately
HALF_OPEN = "half_open"  # Testing — one call is allowed through as a trial


class CircuitBreakerOpen(Exception):
    """Raised when a call is made but the circuit is currently open (blocking)."""
    pass


class CircuitBreaker:
    """
    Stops calling a broken service so it has time to recover.

    How the states change:
      CLOSED  --(5 failures)--> OPEN  --(60 seconds)--> HALF_OPEN
        ^                                                     |
        |---- success ----------------------------------------|
        |---- failure ---------> OPEN (reset the 60s timer)--|
    """

    def __init__(self, failure_threshold=5, recovery_timeout=60):
        self.failure_threshold = failure_threshold  # failures before tripping
        self.recovery_timeout = recovery_timeout    # seconds before retrying
        self.state = CLOSED
        self.failure_count = 0
        self.opened_at = None  # timestamp when the breaker tripped

    def call(self, func):
        """
        Run func() with circuit-breaker protection.

        Usage:
            reply, tokens = breaker.call(lambda: provider.chat(messages))
        """
        # If the breaker is OPEN, check whether enough time has passed.
        if self.state == OPEN:
            seconds_waiting = time.time() - self.opened_at
            if seconds_waiting < self.recovery_timeout:
                # Still too soon — block the call without hitting the service.
                raise CircuitBreakerOpen("Service is down. Try again in 60 seconds.")
            # Enough time has passed — let one test call through.
            self.state = HALF_OPEN
            logger.info("circuit_half_open", extra={"event": "circuit_half_open"})

        # Try the actual call.
        try:
            result = func()
        except Exception:
            # The call failed. Count it and maybe trip the breaker.
            self.failure_count += 1
            logger.warning("circuit_failure", extra={
                "event": "circuit_failure",
                "failure_count": self.failure_count,
                "threshold": self.failure_threshold,
            })
            if self.failure_count >= self.failure_threshold:
                self.state = OPEN
                self.opened_at = time.time()
                logger.error("circuit_opened", extra={
                    "event": "circuit_opened",
                    "failure_count": self.failure_count,
                })
            raise  # always re-raise so the caller sees the original error

        # The call succeeded — reset everything back to normal.
        if self.state != CLOSED:
            logger.info("circuit_closed", extra={"event": "circuit_closed"})
        self.state = CLOSED
        self.failure_count = 0
        return result
