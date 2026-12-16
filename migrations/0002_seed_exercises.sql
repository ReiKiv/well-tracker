-- 0002_seed_exercises.sql — Lean Build v2.5 exercise catalog
-- MWF schedule: Mon=Gym A Push+Legs, Wed=Gym B Pull+Core, Fri=Gym C Full Body, Sat=calisthenics.
-- Working-set rest: 90 seconds strict on all lifts (v2.4 rule).
-- IDs are deterministic slugs so re-seeding is idempotent against existing logs.

INSERT INTO exercises (id, name, gym_slot, target_sets, target_reps_low, target_reps_high, rest_seconds, notes) VALUES
  -- Gym A: Push + Legs
  ('squat-barbell',       'Squat (barbell)',        'GYM_A', 3, 8, 10, 90, 'King of leg moves. Alt: goblet squat, 3x8-10.'),
  ('squat-goblet',        'Squat (goblet)',         'GYM_A', 3, 8, 10, 90, 'Easier alt, load tight to chest.'),
  ('db-bench-press',      'Dumbbell bench press',   'GYM_A', 3, 8, 10, 90, 'Bigger stretch than barbell, fixes imbalance.'),
  ('overhead-press',      'Overhead press',         'GYM_A', 3, 8, 10, 90, 'Shoulder cap. Zero lower-back arch.'),
  ('romanian-deadlift',   'Romanian deadlift',      'GYM_A', 3, 8, 10, 90, 'The hinge. Never feel it in low back.'),
  -- Gym B: Pull + Core
  ('lat-pulldown',        'Lat pulldown',           'GYM_B', 3, 8, 10, 90, 'Elbows to ribs, back pockets. Alt: assisted pull-ups.'),
  ('seated-cable-row',    'Seated cable row',       'GYM_B', 3, 10, 10, 90, 'Blades pinch on the squeeze.'),
  ('walking-lunges',      'Walking lunges',         'GYM_B', 3, 10, 10, 90, '10 per leg. Hips square.'),
  ('face-pulls',          'Face pulls',             'GYM_B', 3, 12, 15, 90, 'Posture insurance. Stop 1-2 in reserve.'),
  ('hanging-knee-raises', 'Hanging knee raises',    'GYM_B', 3, 10, 12, 90, 'Slow descent, no swinging.'),
  ('plank',               'Plank',                  'GYM_B', 3, 30, 45, 90, 'Timed hold. End before hips sag.'),
  -- Gym C: Full Body
  ('deadlift',            'Deadlift',               'GYM_C', 3, 5, 6, 90, 'Heaviest hinge of the week. Bar drags legs.'),
  ('trap-bar-deadlift',   'Trap-bar deadlift',      'GYM_C', 3, 5, 6, 90, 'Alt for deadlift.'),
  ('incline-db-press',    'Incline dumbbell press', 'GYM_C', 3, 8, 10, 90, 'Upper-chest shelf, press slightly back.'),
  ('one-arm-db-row',      'One-arm dumbbell row',    'GYM_C', 3, 10, 10, 90, '10 per side. Zero twist.'),
  ('leg-press',           'Leg press',              'GYM_C', 3, 10, 12, 90, 'Quad/glute volume without spinal load.'),
  ('step-ups',            'Step-ups',               'GYM_C', 3, 10, 12, 90, 'Alt for leg press. Top leg does ALL work.'),
  ('lateral-raises',      'Lateral raises',         'GYM_C', 3, 12, 15, 90, 'Side delts. Stop at shoulder height.'),
  -- Saturday: Calisthenics + Core (one move per category, 3 sets, ~60s rest)
  ('easy-run',            'Easy run',               'SAT', 1, 20, 30, 60, 'Minutes, conversation pace, 20-30 min.'),
  ('hanging-leg-raises',  'Hanging leg raises',     'SAT', 3, 10, 10, 60, 'Core pick. Alts: hollow hold 30s, plank 30-45s.'),
  ('hollow-hold',         'Hollow hold',            'SAT', 3, 30, 30, 60, 'Seconds timed.'),
  ('push-ups',            'Push-ups',               'SAT', 3, 10, 15, 60, 'Push pick. Alts: decline/archer, dips 8-12.'),
  ('inverted-rows',       'Inverted rows',          'SAT', 3, 10, 12, 60, 'Pull pick. Alt: pull-ups, 4 sets near max.'),
  ('bulgarian-split-squats','Bulgarian split squats','SAT', 3, 10, 10, 60, 'Legs pick. Alt: bodyweight lunges.')
ON CONFLICT (id) DO NOTHING;
