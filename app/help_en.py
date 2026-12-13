"""
Help texts of the web platform in English: same structure and keys as app/help.py
(Spanish). ``tests/test_i18n.py`` checks that both files have the same entries.
"""

CONTROLLER_INFO = {
    "cascade": dict(
        tag="Final version of the project",
        short="Two loops: an MPC sets the speed and an LQI corrects the steering.",
        long="The speed MPC anticipates the curves and slows down before entering them; the steering LQI, "
             "with integral action, removes the remaining lateral error. It is the design intended for the "
             "real car."),
    "lqr": dict(
        tag="Linear quadratic regulator",
        short="A single control law computes the steering and the torque together.",
        long="It linearizes the car model around the path and obtains the optimal gain that balances error "
             "against effort. With the exact state it is the most accurate, but it is sensitive to the "
             "encoder noise."),
    "mpc": dict(
        tag="Model predictive control",
        short="At every step it solves an optimization looking several steps ahead.",
        long="It predicts the motion of the car over a horizon, chooses the best sequence of steering and "
             "acceleration and respects the limits of the servo and the motor. It is the most tolerant to "
             "noise."),
}
SCENARIO_INFO = {
    "nominal": "The controller knows the exact state; motors and servo respond instantly.",
    "digital_twin": "Real sensors (encoder and gyroscope), SG90 servo, noise and plant variations.",
}

GENERAL = [
    ("Controller",
     "The \"brain\" that decides how to steer and how much to accelerate. Each controller has its own "
     "parameters, explained below.",
     "Start with the cascade (the final version of the project) and then compare with the LQR and the MPC."),
    ("Scenario",
     "Ideal: the controller knows the exact position of the car and the motors and servo respond "
     "instantly. Digital twin: adds the real sensors (AS5600 encoder and gyroscope), the SG90 servo, "
     "motor noise and small differences in mass and friction, to resemble the real car.",
     "Compare the same controller in both scenarios to see how much the noise degrades it."),
    ("Track",
     "The path the car must follow: the original figure eight of the project, a circle or an oval with "
     "zig-zag waves. Each track tests something different (see the Tracks section).",
     "The controller parameters were tuned on the figure eight: on other tracks the error may grow, and "
     "that is precisely what is worth measuring."),
    ("Simulated time",
     "How many seconds the simulation lasts (at most 120 s). On the figure eight a lap takes about 12 s "
     "with the LQR, 23 s with the MPC and 31 s with the cascade; on the circle it is shorter and on the "
     "wavy oval a little longer.",
     "To get the error per lap, simulate at least one full lap (60 s is a good value)."),
    ("Seed",
     "Number that fixes the randomness of the simulation: sensor and motor noise and the variations of "
     "mass and friction. With the same seed the result repeats exactly; with another seed you get a "
     "different realization of the noise, as if it were another day of tests with another similar car. "
     "It only matters in the digital twin; the ideal scenario has no randomness. It must be an integer "
     "greater than or equal to 0.",
     "To know whether a result is reliable, repeat the experiment with several seeds (for example 1, 2 "
     "and 3) and compare."),
    ("Video",
     "Records the MuJoCo simulation in real time: the 3D view of the car and the path seen from above. "
     "The video appears on the results page and can be downloaded. Recording makes the simulation take "
     "longer, so it is only allowed up to 60 s of simulated time.",
     "If the platform runs on your own computer, the «Open in the MuJoCo viewer» button on the results "
     "page also opens the interactive 3D window, where the camera can be moved."),
    ("Label",
     "Free text to recognize the experiment in the history, for example \"Qi = 80\".",
     "Write in the label what changed with respect to the previous experiment."),
    ("Repetitions",
     "How many times the same experiment is repeated, each time with the next seed (if the seed is 3 and "
     "the repetitions 5, seeds 3 to 7 are used). With 1 a single experiment is launched; with 2 to 10 a "
     "batch is launched and the platform summarizes how many runs were valid and the mean and standard "
     "deviation of their results.",
     "It makes sense in the digital twin, where each seed gives different noise. In the ideal scenario "
     "every seed gives the same result."),
]

PARAMS = {
    # ------------------------------------------------------------------ LQR
    "lqr": {
        "params.v_target": dict(
            what="Constant speed the LQR tries to drive the car at.",
            up="The car goes faster and laps are shorter, but following the curves is harder.",
            down="The car goes slower and follows the path more accurately.",
            tip="The actual speed settles near 0.6 m/s with the default value, because the internal model "
                "of the LQR uses η = 8 instead of the calibrated value (≈ 261)."),
        "params.eta": dict(
            what="Gain η of the internal model: how much acceleration the controller believes each unit of "
                 "torque produces.",
            up="The controller believes the car accelerates easily and asks for less torque.",
            down="The controller believes the car accelerates little and asks for more torque.",
            tip="It only changes what the controller believes, not the simulated car."),
        "params.max_torque": dict(
            what="Maximum torque the controller can ask from the rear motors.",
            up="Accelerates and brakes harder (the physical limit of the motor is 0.098 N·m).",
            down="Accelerates and brakes more gently, but may not reach the desired speed."),
        "params.lookahead": dict(
            what="Distance, measured along the path, to the point the car tries to reach.",
            up="Smoother motion, but the car tends to cut the curves.",
            down="Follows the path more closely, but the steering becomes more nervous."),
        "params.Q": dict(
            what="Four weights that say how much each error matters: progress (e_x), lateral deviation "
                 "(e_y), heading (e_ψ) and speed (e_v). Written separated by commas.",
            up="Raising a weight makes the controller correct that error more strongly.",
            down="Lowering a weight makes that error matter less.",
            tip="The second value (lateral deviation) is the one that most affects the lateral error."),
        "params.R": dict(
            what="Two weights that say how much it \"costs\" to use the steering (δ) and the torque (τ).",
            up="Smoother, more moderate actions, with slower corrections.",
            down="Sharper actions and faster corrections."),
    },
    # ------------------------------------------------------------------ MPC
    "mpc": {
        "params.horizon": dict(
            what="How many steps ahead the MPC predicts. Each step lasts 50 ms, so 12 steps mean looking "
                 "0.6 s ahead.",
            up="Anticipates the curves better, but each computation takes longer and the simulation is slower.",
            down="Faster computation, but it reacts later to the curves."),
        "params.eta": dict(
            what="Gain η of the internal model of the MPC: converts the planned acceleration into the torque "
                 "sent to the motors and defines the acceleration limits.",
            up="Sends less torque for the same planned acceleration.",
            down="Sends more torque for the same planned acceleration.",
            tip="It only changes what the controller believes, not the simulated car."),
        "params.v_max_profile": dict(
            what="Reference speed on the most open stretches of the path.",
            up="Drives faster on the straight parts.",
            down="Drives slower on the straight parts."),
        "params.v_min_profile": dict(
            what="Reference speed on the tightest curves.",
            up="Enters the curves faster; the error may grow.",
            down="Takes the curves slower and more accurately."),
        "params.weights.Q_pos": dict(
            what="Weight of the position error (distance to the path) in the prediction.",
            up="Gives priority to staying on the path.",
            down="Tolerates more distance to the path in exchange for other goals."),
        "params.weights.Q_yaw": dict(
            what="Weight of the heading error (where the car points with respect to the path).",
            up="Keeps the orientation of the path better.",
            down="Tolerates a larger difference in orientation."),
        "params.weights.Q_v": dict(
            what="Weight of the speed error with respect to the speed profile.",
            up="Follows the desired speed more faithfully.",
            down="Allows deviating from the desired speed to improve the trajectory."),
        "params.weights.R_steer": dict(
            what="Cost of steering.",
            up="Steers less and more smoothly.",
            down="Steers more freely."),
        "params.weights.R_accel": dict(
            what="Cost of accelerating or braking.",
            up="Accelerates and brakes more smoothly.",
            down="Accelerates and brakes more freely."),
        "params.weights.R_dsteer": dict(
            what="Cost of changing the steering from one step to the next.",
            up="The steering changes more smoothly and gradually.",
            down="The steering can change abruptly; vibration (zig-zag) may appear."),
        "params.weights.R_daccel": dict(
            what="Cost of changing the acceleration from one step to the next.",
            up="The torque changes more smoothly.",
            down="The torque can change abruptly (alternately accelerating and braking)."),
    },
    # -------------------------------------------------------------- cascade
    "cascade": {
        "params.horizon": dict(
            what="Steps predicted by the speed MPC (outer loop). Each step lasts 20 ms, so 10 steps mean "
                 "looking 0.2 s ahead.",
            up="Anticipates the speed changes of the profile earlier.",
            down="Reacts later to the speed changes."),
        "params.eta": dict(
            what="Gain η (torque → acceleration) used by the speed MPC. 260.8 is the calibrated value of the "
                 "simulated car.",
            up="The MPC believes the car accelerates easily and asks for less torque.",
            down="The MPC believes the car accelerates little and asks for more torque.",
            tip="If it moves far from the calibrated value, the speed control loses accuracy."),
        "params.q_v": dict(
            what="Weight of the speed error in the speed MPC.",
            up="Follows the desired speed more strongly.",
            down="Follows the desired speed more loosely."),
        "params.r_u": dict(
            what="Cost of using torque in the speed MPC.",
            up="More moderate torque and slower speed changes.",
            down="More aggressive torque and faster speed changes."),
        "params.v_max_profile": dict(
            what="Reference speed on the most open stretches of the path.",
            up="Drives faster on the straight parts.",
            down="Drives slower on the straight parts."),
        "params.v_min_profile": dict(
            what="Reference speed on the tightest curves.",
            up="Enters the curves faster; the error may grow.",
            down="Takes the curves slower and more accurately."),
        "params.Q_lat": dict(
            what="Weight of the lateral error in the steering control (LQI, inner loop).",
            up="Corrects the distance to the path more strongly.",
            down="Corrects the distance to the path more gently."),
        "params.Q_yaw": dict(
            what="Weight of the heading error in the steering control.",
            up="Keeps the orientation of the path better.",
            down="Tolerates a larger difference in orientation."),
        "params.Qi": dict(
            what="Weight of the integral (the accumulated sum) of the lateral error. It removes a small "
                 "deviation that persists over time.",
            up="Removes persistent deviations sooner; if too high, it may cause oscillations.",
            down="Calmer response, but a small constant deviation may remain."),
        "params.R": dict(
            what="Cost of steering in the steering control.",
            up="Steers more smoothly and corrects more slowly.",
            down="Steers more decisively and corrects faster."),
        "params.lookahead_straight": dict(
            what="Look-ahead distance on the open stretches of the path.",
            up="Smoother motion on the straights.",
            down="Follows the path more closely on the straights."),
        "params.lookahead_curve": dict(
            what="Look-ahead distance on tight curves. Between a straight and a curve, the value changes "
                 "gradually from one to the other.",
            up="Smoother curves, but it tends to cut them.",
            down="Follows the curve more closely, with more nervous steering."),
    },
}

SHAPES = {
    "figure_eight": dict(
        name="Figure eight",
        what="The original track of the project (lemniscate of Bernoulli): two curves in opposite directions "
             "joined by a crossing in the center.",
        tests="Left and right curves and the change of direction at the crossing. It is the reference for "
              "comparing with the results of the project."),
    "circle": dict(
        name="Circle",
        what="A curve of constant radius, always to the same side.",
        tests="The steady-state error: whether the controller leaves a fixed offset from the path. It is "
              "useful to see the effect of the LQI integral (Qi) in the cascade."),
    "wavy_oval": dict(
        name="Wavy oval",
        what="An oval with zig-zag waves added along the whole lap.",
        tests="Fast, consecutive changes of direction. It is where the ability to anticipate the curves "
              "(the MPC) and the smoothness of the steering show the most."),
}

TRACK = {
    "track.scale": dict(
        what="Size of the figure eight: distance from the center to the end of each loop.",
        up="Larger track and more open (easier) curves.",
        down="Smaller track and tighter (harder) curves."),
    "track.radius": dict(
        what="Radius of the circle.",
        up="More open curve and longer lap.",
        down="Tighter curve; below 15 cm the car cannot turn that much and the platform does not accept "
             "the experiment."),
    "track.semi_axis_x": dict(
        what="Half width of the oval, in the horizontal direction.",
        up="Longer oval with tighter ends.",
        down="Shorter oval."),
    "track.semi_axis_y": dict(
        what="Half height of the oval, in the vertical direction.",
        up="Rounder oval with more open ends.",
        down="Flatter oval with tighter ends."),
    "track.waves": dict(
        what="How many waves (zig-zags) the whole lap has. It must be an integer.",
        up="Shorter, more frequent waves: tighter and harder curves.",
        down="Longer, smoother waves; with 0 it is a plain oval."),
    "track.amplitude": dict(
        what="How far each wave departs from the oval, outwards and inwards.",
        up="More pronounced zig-zag and tighter curves.",
        down="Smoother zig-zag; with 0 it is a plain oval.",
        tip="If the tightest curve falls below a 15 cm radius, the platform warns and does not launch the "
            "experiment."),
}

TWIN = {
    "uncertainty.servo.update_rate_hz": dict(
        what="How many times per second the steering servo receives a new command. An analog SG90 servo "
             "works at 50 Hz.",
        up="The steering responds almost without delay.",
        down="The steering receives the commands with delay; the car may weave.",
        tip="It is the error source that most affects the cascade: compare 50 Hz with 200 Hz."),
    "uncertainty.servo.deadband_deg": dict(
        what="Dead band: angle changes smaller than this value do not move the servo.",
        up="Small steering corrections are lost.",
        down="The servo also responds to small corrections."),
    "uncertainty.gyro.noise_density_dps": dict(
        what="Noise of the IMU gyroscope, which measures how fast the car turns (MPU-6050 datasheet).",
        up="The heading estimate is noisier.",
        down="The heading estimate is cleaner."),
    "uncertainty.gyro.bias_std_dps": dict(
        what="Gyroscope bias: a small constant error in the turn measurement. Its value changes with each "
             "seed.",
        up="The estimated position drifts away from the real one faster.",
        down="The position estimate stays close to the real one for longer."),
    "uncertainty.motor.noise_rel": dict(
        what="Motor noise: random variation of the delivered torque (0.02 = 2 %).",
        up="The speed varies more.",
        down="The motor delivers the requested torque more exactly."),
    "uncertainty.plant.mass_std": dict(
        what="Variation of the car mass with respect to the model (0.05 = 5 %). Each seed draws a different "
             "mass.",
        up="The differences between the car and the controller model are larger.",
        down="The car is closer to the model."),
    "uncertainty.plant.friction_std": dict(
        what="Variation of the friction with the floor (0.10 = 10 %). Each seed draws a different friction.",
        up="The tire grip changes more from one simulation to another.",
        down="The grip is closer to that of the model."),
}

RESULTS = [
    ("laps", "Full laps of the track during the simulation."),
    ("mean_lap_rms_cm", "Mean lateral RMS error of the full laps: the main measure. The smaller, the better "
                        "the car follows the path."),
    ("worst_lap_rms_cm", "Lateral RMS error of the worst lap."),
    ("rms_cm", "Lateral RMS error of the whole simulation (without the first 2 s). Useful even without full "
               "laps."),
    ("max_abs_error_cm", "The largest distance between the car and the path during the whole simulation."),
    ("mean_speed", "Average speed of the car."),
    ("final_estimation_error_cm", "Difference between where the controller believes the car is and where it "
                                  "really is, at the end. It is 0 in the ideal scenario."),
    ("lost_track_at_s", "Moment the car left the path (more than 30 cm of error). \"—\" if it did not."),
    ("unstable_at_s", "Moment the simulation became unstable and stopped. \"—\" if everything was normal."),
]

TOOLS = [
    ("New experiment", "Form to choose the controller, the scenario and the parameters, and launch the "
                       "simulation."),
    ("History", "List of every experiment, with its state and RMS error. Clicking the name opens the "
                "results."),
    ("Filters", "Above the history: search by label or id and filter by controller, scenario, track, state "
                "or only your own experiments."),
    ("Compare", "Tick 2 to 6 finished experiments in the history and press «Compare selected»: the plots are "
                "overlaid and a table shows their parameters and results side by side."),
    ("Batches", "With «Repetitions» greater than 1, the same experiment is launched with several seeds and "
                "its page summarizes the valid runs, the mean and the standard deviation."),
    ("Delete", "The trash button of each row of the history deletes that experiment with all its files, and "
               "«Delete my experiments» deletes all your finished ones. Each person can only delete the "
               "experiments launched from their own browser; on the computer that runs the platform any of "
               "them can be deleted. It frees disk space (videos take the most). It asks for confirmation and "
               "cannot be undone."),
    ("Repeat with other parameters", "Button on the results page that opens the form with the same values, "
                                     "to change only what you want to compare."),
    ("Downloads", "timeseries.csv (all the data of the run, every 2 ms), summary.json (the summary of "
                  "results) and config.yaml (the exact configuration, to repeat the experiment with run.py)."),
    ("Video and MuJoCo viewer", "On the results page: the video of the run (if «Record video» was ticked) "
                                "and, when the platform runs on the same computer, the «Open in the MuJoCo "
                                "viewer» button, which repeats the experiment in the interactive 3D window "
                                "(rotate with the mouse, zoom with the wheel)."),
    ("API", "Page /docs to use the platform from other programs (Python, PowerShell). It is explained in the "
            "API manual."),
]

COMPARE_BATCH = [
    ("Compare experiments",
     "In the history, tick 2 to 6 finished experiments and press «Compare selected». The page overlays their "
     "trajectories, lateral errors and speeds (each with a color and a line style) and shows a table with "
     "their changed parameters and their results side by side."),
    ("Batches of seeds",
     "In the form, «Repetitions» greater than 1 launches the same experiment with consecutive seeds. The "
     "batch page shows how many runs were valid and the mean ± standard deviation of their results, and lets "
     "you compare them."),
    ("Valid run",
     "A run is valid if the car did not leave the path, the simulation was stable and the lateral error never "
     "exceeded 30 cm (the same criterion as notebook 05). The statistics of a batch use only the valid runs."),
]

LQR_TWIN = ("The pure LQR, with its original values (maximum torque 0.08 N·m and speed 0.5 m/s), becomes "
            "unstable in the digital twin. There the speed seen by the controller comes from the AS5600 encoder "
            "of the rear wheel, with a delay of about 10 ms, and its speed loop does not tolerate it: the torque "
            "jumps from one limit to the other (±0.08 N·m), the wheel slips, the measured speed is no longer "
            "reliable and the car loses control (notebook 05: 0 of 5 valid runs). It is a result of the project, "
            "not a failure of the platform.")
LQR_TWIN_FIX = ("That is why the platform uses in this scenario the setting maximum torque 0.01 N·m and target "
                "speed 0.45 m/s: the torque no longer saturates, the wheel does not slip and the LQR completes most "
                "runs on the figure eight (6 to 7 of every 10 seeds, depending on the computer) and all of them on "
                "the circle. The ones that fail are due to odometry drift, which affects every controller; on the "
                "wavy oval, which is more demanding, the LQR still fails for most seeds.")
LQR_TWIN_PRESET = {"params.max_torque": 0.01, "params.v_target": 0.45}

TIPS = [
    "Change one parameter at a time and write the change in the label.",
    "Simulate at least one full lap so that the error per lap appears.",
    "In the digital twin, use a batch of several seeds before drawing conclusions.",
    "To compare controllers or settings, tick them in the history and use «Compare selected».",
    "Use \"Repeat with other parameters\" to always start from the same base experiment.",
    "If the car leaves the path or the simulation becomes unstable, go back to a value close to the "
    "original: the platform records it as a result, not as a failure.",
    "With its original values, the pure LQR becomes unstable in the digital twin; with the recommended "
    "setting (maximum torque 0.01 N·m and target speed 0.45 m/s) it completes the run for most seeds.",
]
