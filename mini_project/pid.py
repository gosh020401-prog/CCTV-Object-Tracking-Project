import time

class PID:
    def __init__(self, kp, ki, kd,
                 near_max_dps=4, near_threshold=80, near_kp_scale=0.2,
                 base_max_dps=20, coarse_max_dps=50, large_error_threshold=150,
                 d_filter_alpha=0.2):
        self.kp = kp
        self.ki = ki
        self.kd = kd

        self.near_max_dps = near_max_dps
        self.near_threshold = near_threshold
        self.near_kp_scale = near_kp_scale

        self.base_max_dps = base_max_dps
        self.coarse_max_dps = coarse_max_dps
        self.large_error_threshold = large_error_threshold
        self.d_filter_alpha = d_filter_alpha

        self.integral = 0
        self.prev_measurement = None
        self.filtered_deriv = 0
        self.prev_time = time.time()
        self.current_zone = "near"

    def reset(self):
        self.integral = 0
        self.prev_measurement = None
        self.filtered_deriv = 0
        self.prev_time = time.time()
        self.current_zone = "near"

    def update(self, error, measurement):
        now = time.time()
        dt = now - self.prev_time
        dt = min(max(dt, 1e-3), 0.2)
        self.prev_time = now

        abs_err = abs(error)
        HYSTERESIS = 15

        if self.current_zone == "coarse":
            if abs_err < self.large_error_threshold - HYSTERESIS:
                self.current_zone = "base"
        elif self.current_zone == "base":
            if abs_err > self.large_error_threshold:
                self.current_zone = "coarse"
            elif abs_err < self.near_threshold - HYSTERESIS:
                self.current_zone = "near"
        else:
            if abs_err > self.near_threshold:
                self.current_zone = "base"

        if self.current_zone == "coarse":
            output_limit = self.coarse_max_dps * dt
            self.integral = 0
            self.prev_measurement = measurement
            output = self.kp * error
            return max(-output_limit, min(output_limit, output))

        if self.current_zone == "near":
            output_limit = self.near_max_dps * dt
            effective_kp = self.kp * self.near_kp_scale
        else:
            output_limit = self.base_max_dps * dt
            effective_kp = self.kp

        self.integral += error * dt
        self.integral = max(-50, min(50, self.integral))

        if self.prev_measurement is None:
            raw_deriv = 0
        else:
            raw_deriv = -(measurement - self.prev_measurement) / dt
        self.prev_measurement = measurement

        self.filtered_deriv = (
            self.d_filter_alpha * raw_deriv
            + (1 - self.d_filter_alpha) * self.filtered_deriv
        )

        output = (effective_kp * error) + (self.ki * self.integral) + (self.kd * self.filtered_deriv)
        output = max(-output_limit, min(output_limit, output))
        return output
