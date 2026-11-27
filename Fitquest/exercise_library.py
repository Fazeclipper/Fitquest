import json
import urllib.request

import click

IMAGE_BASE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
DATASET_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"

# (slug, name, category, equipment, muscle, level, coaching cues)
EXERCISES = [
    # ---- Legs & glutes ----
    ("Bodyweight_Squat", "Bodyweight Squat", "strength", "body only", "legs", "beginner",
     "Feet shoulder-width, toes slightly out. Sit back and down like into a chair. Chest up, knees follow toes. Drive through the whole foot to stand."),
    ("Barbell_Squat", "Barbell Back Squat", "strength", "barbell", "legs", "intermediate",
     "Bar on upper back, brace your core. Break at hips and knees together. Go as deep as you can with a neutral spine, then drive up."),
    ("Dumbbell_Lunges", "Dumbbell Lunge", "strength", "dumbbell", "legs", "beginner",
     "Long step forward, lower until both knees are about 90 degrees. Front knee stays over the foot. Push back to start and switch legs."),
    ("Barbell_Walking_Lunge", "Walking Lunge", "strength", "barbell", "legs", "beginner",
     "Step forward into a lunge, then bring the back foot through into the next step. Stay tall and keep a steady rhythm."),
    ("Step-up_with_Knee_Raise", "Step-Up with Knee Raise", "strength", "body only", "glutes", "beginner",
     "Step onto a box with your whole foot, drive up and lift the other knee. Step down with control. Do all reps on one side, then switch."),
    ("Butt_Lift_Bridge", "Glute Bridge", "strength", "body only", "glutes", "beginner",
     "Lie on your back, knees bent. Squeeze your glutes and lift your hips until body is in a straight line. Pause at the top, lower slowly."),
    ("Barbell_Hip_Thrust", "Barbell Hip Thrust", "strength", "barbell", "glutes", "intermediate",
     "Upper back on a bench, bar over hips. Drive hips up, chin tucked, ribs down. Squeeze glutes hard at the top for one second."),
    ("Romanian_Deadlift", "Romanian Deadlift", "strength", "barbell", "hamstrings", "intermediate",
     "Soft knees, push your hips back and slide the bar down your thighs. Feel the stretch in your hamstrings, keep back flat, then stand tall."),
    ("Stiff-Legged_Dumbbell_Deadlift", "Dumbbell Stiff-Leg Deadlift", "strength", "dumbbell", "hamstrings", "beginner",
     "Dumbbells in front of thighs. Hinge at the hips with a flat back until you feel a hamstring stretch, then squeeze glutes to return."),
    ("Barbell_Deadlift", "Barbell Deadlift", "strength", "barbell", "back", "intermediate",
     "Bar over mid-foot. Grip, flatten your back, chest up. Push the floor away and stand tall. Lower with the same straight back."),
    ("Leg_Press", "Leg Press", "strength", "machine", "legs", "beginner",
     "Feet hip-width on the platform. Lower until knees reach about 90 degrees without your lower back lifting. Press up without locking knees."),
    ("Standing_Calf_Raises", "Standing Calf Raise", "strength", "machine", "calves", "beginner",
     "Rise onto the balls of your feet as high as you can, pause, then lower slowly into a full stretch."),

    # ---- Chest & triceps ----
    ("Pushups", "Push-Up", "strength", "body only", "chest", "beginner",
     "Hands under shoulders, body in one straight line. Lower chest to the floor, elbows at about 45 degrees. Push the floor away. Knees down to make it easier."),
    ("Push-Up_Wide", "Wide Push-Up", "strength", "body only", "chest", "beginner",
     "Hands wider than shoulders. Keep the core tight and lower under control. More chest, less triceps."),
    ("Plyo_Push-up", "Plyometric Push-Up", "cardio", "body only", "chest", "intermediate",
     "Lower like a normal push-up, then push explosively so your hands leave the floor. Land softly and go straight into the next rep."),
    ("Barbell_Bench_Press_-_Medium_Grip", "Barbell Bench Press", "strength", "barbell", "chest", "beginner",
     "Shoulder blades squeezed, feet planted. Lower the bar to mid-chest, then press up and slightly back. Always use a spotter for heavy sets."),
    ("Dumbbell_Bench_Press", "Dumbbell Bench Press", "strength", "dumbbell", "chest", "beginner",
     "Dumbbells over your chest. Lower until elbows are just below the bench, then press up and bring them together."),
    ("Cable_Crossover", "Cable Crossover", "strength", "cable", "chest", "beginner",
     "Slight bend in elbows, step forward. Hug the handles together in front of your chest, squeeze, and open back slowly."),
    ("Dips_-_Triceps_Version", "Triceps Dip", "strength", "body only", "triceps", "beginner",
     "Body upright, elbows back. Lower until elbows are about 90 degrees, then press up to straight arms."),
    ("Bench_Dips", "Bench Dip", "strength", "body only", "triceps", "beginner",
     "Hands on a bench behind you. Bend elbows to lower your hips, keep your back close to the bench, then push up."),
    ("Triceps_Pushdown", "Triceps Pushdown", "strength", "cable", "triceps", "beginner",
     "Elbows pinned to your sides. Push the bar down until arms are straight, squeeze, and let it rise slowly."),

    # ---- Back & biceps ----
    ("Pullups", "Pull-Up", "strength", "body only", "back", "intermediate",
     "Hang with hands just wider than shoulders. Pull your chest towards the bar, elbows down. Lower all the way with control."),
    ("Chin-Up", "Chin-Up", "strength", "body only", "back", "beginner",
     "Palms facing you, shoulder-width. Pull until your chin is over the bar, then lower slowly to straight arms."),
    ("Wide-Grip_Lat_Pulldown", "Lat Pulldown", "strength", "cable", "back", "beginner",
     "Wide grip, chest up. Pull the bar to your upper chest by driving elbows down. Control it back up."),
    ("Bent_Over_Barbell_Row", "Bent-Over Barbell Row", "strength", "barbell", "back", "beginner",
     "Hinge forward with a flat back. Pull the bar to your belly button, squeeze shoulder blades, lower slowly."),
    ("One-Arm_Dumbbell_Row", "One-Arm Dumbbell Row", "strength", "dumbbell", "back", "beginner",
     "Hand and knee on a bench. Pull the dumbbell towards your hip, elbow close to your body. Lower with control."),
    ("Seated_Cable_Rows", "Seated Cable Row", "strength", "cable", "back", "beginner",
     "Sit tall, slight knee bend. Pull the handle to your stomach, squeeze your back, then let arms extend without rounding."),
    ("Dumbbell_Bicep_Curl", "Dumbbell Biceps Curl", "strength", "dumbbell", "biceps", "beginner",
     "Elbows at your sides. Curl the weights up, squeeze, lower slowly. No swinging."),
    ("Barbell_Curl", "Barbell Curl", "strength", "barbell", "biceps", "beginner",
     "Shoulder-width grip. Curl the bar up keeping elbows still, then lower all the way down."),
    ("Cross_Body_Hammer_Curl", "Cross-Body Hammer Curl", "strength", "dumbbell", "biceps", "beginner",
     "Palms facing in. Curl one dumbbell across your body towards the opposite shoulder, lower, then switch."),

    # ---- Shoulders ----
    ("Dumbbell_Shoulder_Press", "Dumbbell Shoulder Press", "strength", "dumbbell", "shoulders", "intermediate",
     "Dumbbells at shoulder height, core braced. Press up until arms are straight overhead, lower back to shoulders."),
    ("Seated_Side_Lateral_Raise", "Lateral Raise", "strength", "dumbbell", "shoulders", "beginner",
     "Slight bend in elbows. Raise the dumbbells out to the side to shoulder height, lead with the elbows, lower slowly."),

    # ---- Core ----
    ("Plank", "Plank", "core", "body only", "core", "beginner",
     "Forearms under shoulders, body in a straight line from head to heels. Squeeze glutes and brace like someone is about to poke your stomach. Breathe."),
    ("Push_Up_to_Side_Plank", "Push-Up to Side Plank", "core", "body only", "core", "beginner",
     "Do a push-up, then rotate onto one hand and reach the other arm to the ceiling. Return and repeat on the other side."),
    ("Crunches", "Crunch", "core", "body only", "core", "beginner",
     "Lie on your back, knees bent. Curl your shoulders off the floor using your abs, not your neck. Lower slowly."),
    ("Russian_Twist", "Russian Twist", "core", "body only", "core", "intermediate",
     "Sit leaning back slightly, feet up or down. Rotate your chest side to side, touching the floor beside each hip."),
    ("Bent-Knee_Hip_Raise", "Reverse Crunch", "core", "body only", "core", "beginner",
     "On your back, knees bent at 90 degrees. Curl your hips off the floor towards your chest, lower slowly without swinging."),
    ("Superman", "Superman", "mobility", "body only", "lower back", "beginner",
     "Lie face down. Lift arms, chest and legs off the floor at the same time, hold for a second, lower slowly."),

    # ---- Conditioning ----
    ("Mountain_Climbers", "Mountain Climbers", "cardio", "body only", "full body", "beginner",
     "Start in a high plank. Drive knees towards your chest one at a time, fast but with hips level."),
    ("One-Arm_Kettlebell_Swings", "Kettlebell Swing", "cardio", "kettlebell", "full body", "intermediate",
     "Hinge, hike the bell back between your legs, then snap your hips forward so it floats to chest height. Power comes from hips, not arms."),
    ("Box_Jump_Multiple_Response", "Box Jump", "cardio", "other", "legs", "beginner",
     "Swing arms and jump onto the box, landing softly with bent knees. Step down, reset, repeat."),
]


def image_urls(slug):
    return IMAGE_BASE + slug + "/0.jpg", IMAGE_BASE + slug + "/1.jpg"


def seed_exercises(db):
    for slug, name, category, equipment, muscle, level, cues in EXERCISES:
        start, end = image_urls(slug)
        db.execute(
            "INSERT OR IGNORE INTO exercises "
            "(slug, name, category, equipment, muscle, level, instructions, image_start, image_end) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (slug, name, category, equipment, muscle, level, cues, start, end),
        )


@click.command("import-exercises")
def import_exercises_command():
    """Download the full Free Exercise DB (800+ exercises) into our library."""
    from .db import get_db
    click.echo("Downloading exercise dataset...")
    with urllib.request.urlopen(DATASET_URL, timeout=30) as resp:
        data = json.load(resp)
    db = get_db()
    added = 0
    for ex in data:
        images = ex.get("images") or []
        start = IMAGE_BASE + images[0] if images else None
        end = IMAGE_BASE + images[1] if len(images) > 1 else start
        cur = db.execute(
            "INSERT OR IGNORE INTO exercises "
            "(slug, name, category, equipment, muscle, level, instructions, image_start, image_end) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ex["id"], ex["name"], ex.get("category") or "strength",
             ex.get("equipment") or "body only",
             (ex.get("primaryMuscles") or ["full body"])[0],
             ex.get("level") or "beginner",
             " ".join(ex.get("instructions") or []), start, end),
        )
        added += cur.rowcount
    db.commit()
    click.echo(f"Added {added} new exercises.")
