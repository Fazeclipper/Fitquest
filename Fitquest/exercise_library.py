import json
import os

IMAGE_BASE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "exercises.json")

# Muscle -> body area (what the trainer picks in the filter)
AREA_OF = {
    "biceps": "Arms", "triceps": "Arms", "forearms": "Arms",
    "shoulders": "Shoulders", "neck": "Shoulders",
    "chest": "Chest",
    "lats": "Back", "middle back": "Back", "lower back": "Back", "traps": "Back",
    "abdominals": "Core",
    "glutes": "Glutes", "abductors": "Glutes",
    "quadriceps": "Legs", "hamstrings": "Legs", "calves": "Legs", "adductors": "Legs",
}
AREAS = ["Arms", "Back", "Chest", "Core", "Glutes", "Legs", "Shoulders"]

# Friendlier names + coaching cues written for this project (these keep the
# dataset's images and muscles but replace its name and instructions).
CURATED = {
    'Bodyweight_Squat': ('Bodyweight Squat',
        'Feet shoulder-width, toes slightly out. Sit back and down like into a chair. Chest up, knees follow toes. Drive through the whole foot to stand.'),
    'Barbell_Squat': ('Barbell Back Squat',
        'Bar on upper back, brace your core. Break at hips and knees together. Go as deep as you can with a neutral spine, then drive up.'),
    'Dumbbell_Lunges': ('Dumbbell Lunge',
        'Long step forward, lower until both knees are about 90 degrees. Front knee stays over the foot. Push back to start and switch legs.'),
    'Barbell_Walking_Lunge': ('Walking Lunge',
        'Step forward into a lunge, then bring the back foot through into the next step. Stay tall and keep a steady rhythm.'),
    'Step-up_with_Knee_Raise': ('Step-Up with Knee Raise',
        'Step onto a box with your whole foot, drive up and lift the other knee. Step down with control. Do all reps on one side, then switch.'),
    'Butt_Lift_Bridge': ('Glute Bridge',
        'Lie on your back, knees bent. Squeeze your glutes and lift your hips until body is in a straight line. Pause at the top, lower slowly.'),
    'Barbell_Hip_Thrust': ('Barbell Hip Thrust',
        'Upper back on a bench, bar over hips. Drive hips up, chin tucked, ribs down. Squeeze glutes hard at the top for one second.'),
    'Romanian_Deadlift': ('Romanian Deadlift',
        'Soft knees, push your hips back and slide the bar down your thighs. Feel the stretch in your hamstrings, keep back flat, then stand tall.'),
    'Stiff-Legged_Dumbbell_Deadlift': ('Dumbbell Stiff-Leg Deadlift',
        'Dumbbells in front of thighs. Hinge at the hips with a flat back until you feel a hamstring stretch, then squeeze glutes to return.'),
    'Barbell_Deadlift': ('Barbell Deadlift',
        'Bar over mid-foot. Grip, flatten your back, chest up. Push the floor away and stand tall. Lower with the same straight back.'),
    'Leg_Press': ('Leg Press',
        'Feet hip-width on the platform. Lower until knees reach about 90 degrees without your lower back lifting. Press up without locking knees.'),
    'Standing_Calf_Raises': ('Standing Calf Raise',
        'Rise onto the balls of your feet as high as you can, pause, then lower slowly into a full stretch.'),
    'Pushups': ('Push-Up',
        'Hands under shoulders, body in one straight line. Lower chest to the floor, elbows at about 45 degrees. Push the floor away. Knees down to make it easier.'),
    'Push-Up_Wide': ('Wide Push-Up',
        'Hands wider than shoulders. Keep the core tight and lower under control. More chest, less triceps.'),
    'Plyo_Push-up': ('Plyometric Push-Up',
        'Lower like a normal push-up, then push explosively so your hands leave the floor. Land softly and go straight into the next rep.'),
    'Barbell_Bench_Press_-_Medium_Grip': ('Barbell Bench Press',
        'Shoulder blades squeezed, feet planted. Lower the bar to mid-chest, then press up and slightly back. Always use a spotter for heavy sets.'),
    'Dumbbell_Bench_Press': ('Dumbbell Bench Press',
        'Dumbbells over your chest. Lower until elbows are just below the bench, then press up and bring them together.'),
    'Cable_Crossover': ('Cable Crossover',
        'Slight bend in elbows, step forward. Hug the handles together in front of your chest, squeeze, and open back slowly.'),
    'Dips_-_Triceps_Version': ('Triceps Dip',
        'Body upright, elbows back. Lower until elbows are about 90 degrees, then press up to straight arms.'),
    'Bench_Dips': ('Bench Dip',
        'Hands on a bench behind you. Bend elbows to lower your hips, keep your back close to the bench, then push up.'),
    'Triceps_Pushdown': ('Triceps Pushdown',
        'Elbows pinned to your sides. Push the bar down until arms are straight, squeeze, and let it rise slowly.'),
    'Pullups': ('Pull-Up',
        'Hang with hands just wider than shoulders. Pull your chest towards the bar, elbows down. Lower all the way with control.'),
    'Chin-Up': ('Chin-Up',
        'Palms facing you, shoulder-width. Pull until your chin is over the bar, then lower slowly to straight arms.'),
    'Wide-Grip_Lat_Pulldown': ('Lat Pulldown',
        'Wide grip, chest up. Pull the bar to your upper chest by driving elbows down. Control it back up.'),
    'Bent_Over_Barbell_Row': ('Bent-Over Barbell Row',
        'Hinge forward with a flat back. Pull the bar to your belly button, squeeze shoulder blades, lower slowly.'),
    'One-Arm_Dumbbell_Row': ('One-Arm Dumbbell Row',
        'Hand and knee on a bench. Pull the dumbbell towards your hip, elbow close to your body. Lower with control.'),
    'Seated_Cable_Rows': ('Seated Cable Row',
        'Sit tall, slight knee bend. Pull the handle to your stomach, squeeze your back, then let arms extend without rounding.'),
    'Dumbbell_Bicep_Curl': ('Dumbbell Biceps Curl',
        'Elbows at your sides. Curl the weights up, squeeze, lower slowly. No swinging.'),
    'Barbell_Curl': ('Barbell Curl',
        'Shoulder-width grip. Curl the bar up keeping elbows still, then lower all the way down.'),
    'Cross_Body_Hammer_Curl': ('Cross-Body Hammer Curl',
        'Palms facing in. Curl one dumbbell across your body towards the opposite shoulder, lower, then switch.'),
    'Dumbbell_Shoulder_Press': ('Dumbbell Shoulder Press',
        'Dumbbells at shoulder height, core braced. Press up until arms are straight overhead, lower back to shoulders.'),
    'Seated_Side_Lateral_Raise': ('Lateral Raise',
        'Slight bend in elbows. Raise the dumbbells out to the side to shoulder height, lead with the elbows, lower slowly.'),
    'Plank': ('Plank',
        'Forearms under shoulders, body in a straight line from head to heels. Squeeze glutes and brace like someone is about to poke your stomach. Breathe.'),
    'Push_Up_to_Side_Plank': ('Push-Up to Side Plank',
        'Do a push-up, then rotate onto one hand and reach the other arm to the ceiling. Return and repeat on the other side.'),
    'Crunches': ('Crunch',
        'Lie on your back, knees bent. Curl your shoulders off the floor using your abs, not your neck. Lower slowly.'),
    'Russian_Twist': ('Russian Twist',
        'Sit leaning back slightly, feet up or down. Rotate your chest side to side, touching the floor beside each hip.'),
    'Bent-Knee_Hip_Raise': ('Reverse Crunch',
        'On your back, knees bent at 90 degrees. Curl your hips off the floor towards your chest, lower slowly without swinging.'),
    'Superman': ('Superman',
        'Lie face down. Lift arms, chest and legs off the floor at the same time, hold for a second, lower slowly.'),
    'Mountain_Climbers': ('Mountain Climbers',
        'Start in a high plank. Drive knees towards your chest one at a time, fast but with hips level.'),
    'One-Arm_Kettlebell_Swings': ('Kettlebell Swing',
        'Hinge, hike the bell back between your legs, then snap your hips forward so it floats to chest height. Power comes from hips, not arms.'),
    'Box_Jump_Multiple_Response': ('Box Jump',
        'Swing arms and jump onto the box, landing softly with bent knees. Step down, reset, repeat.'),
}


def area_of(muscle):
    return AREA_OF.get(muscle, "Full body")


def load_dataset():
    with open(DATA_FILE, encoding="utf8") as f:
        return json.load(f)


def seed_exercises(db):
    """Insert every exercise. Curated ones go first so their nicer names win."""
    data = load_dataset()
    data.sort(key=lambda e: e["id"] not in CURATED)
    rows = []
    for e in data:
        primary = e["primary"] or ["full body"]
        muscles = list(dict.fromkeys(primary + e["secondary"]))
        areas = list(dict.fromkeys(area_of(m) for m in muscles))
        name, cues = CURATED.get(e["id"], (e["name"], e["instructions"]))
        imgs = [IMAGE_BASE + p for p in e["images"]]
        rows.append((e["id"], name, e["category"], e["equipment"], primary[0],
                     ",".join(muscles), area_of(primary[0]), ",".join(areas),
                     e["level"], cues, imgs[0], imgs[-1]))
    db.executemany(
        """INSERT OR IGNORE INTO exercises (slug, name, category, equipment, muscle, muscles,
               area, areas, level, instructions, image_start, image_end)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", rows)
