import asyncio
from datetime import datetime, timedelta
import json
import time
import uuid
from pathlib import Path

ALARMS_FILE = Path(__file__).resolve().parent / "alarms.json"
alarm_tasks = set()


def load_alarms():
    if not ALARMS_FILE.exists():
        return []

    stored_alarms = json.loads(ALARMS_FILE.read_text(encoding="utf-8"))
    if not isinstance(stored_alarms, list):
        raise ValueError(f"{ALARMS_FILE} must contain a list of alarms.")
    for alarm in stored_alarms:
        if (
            not isinstance(alarm, dict)
            or not isinstance(alarm.get("id"), str)
            or not isinstance(alarm.get("label"), str)
            or isinstance(alarm.get("timestamp"), bool)
            or not isinstance(alarm.get("timestamp"), (int, float))
        ):
            raise ValueError(f"{ALARMS_FILE} contains an invalid alarm.")
    return stored_alarms


def save_alarms(stored_alarms):
    temporary_file = ALARMS_FILE.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(stored_alarms, indent=2), encoding="utf-8")
    temporary_file.replace(ALARMS_FILE)


alarms = load_alarms()


async def announce_alarm(client, speaker, label, model, config):
    alarm_config = {**config, "tools": []}
    async with client.aio.live.connect(model=model, config=alarm_config) as session:
        await session.send_realtime_input(
            text=f"The alarm for {label} is due. Speak a short reminder now."
        )
        async for msg in session.receive():
            content = msg.server_content
            if not content:
                continue
            if content.model_turn:
                for part in content.model_turn.parts:
                    if part.inline_data:
                        await asyncio.to_thread(speaker.write, part.inline_data.data)
            if content.turn_complete:
                break


def track_announcement(client, speaker, label, model, config):
    task = asyncio.create_task(
        announce_alarm(client, speaker, label, model, config)
    )
    alarm_tasks.add(task)

    def on_alarm_done(done_task):
        alarm_tasks.discard(done_task)
        if not done_task.cancelled():
            error = done_task.exception()
            if error:
                print("[alarm error]", error)

    task.add_done_callback(on_alarm_done)


def set_alarm(args):
    label = args.get("label", "Alarm")
    minutes = args.get("minutes_from_now")
    alarm_time = args.get("time_24h")

    if not isinstance(label, str):
        raise ValueError("Alarm label must be text.")
    if (minutes is None) == (alarm_time is None):
        raise ValueError("Provide either minutes_from_now or time_24h.")

    if minutes is not None:
        if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes < 0:
            raise ValueError("minutes_from_now must be a non-negative integer.")
        alarm_at = datetime.fromtimestamp(time.time() + minutes * 60)
    else:
        if not isinstance(alarm_time, str):
            raise ValueError("time_24h must use HH:MM format.")
        try:
            alarm_clock = datetime.strptime(alarm_time, "%H:%M").time()
        except ValueError as error:
            raise ValueError("time_24h must use HH:MM format.") from error

        now = datetime.now()
        alarm_at = datetime.combine(now.date(), alarm_clock)
        if alarm_at <= now:
            alarm_at += timedelta(days=1)

    alarm = {
        "id": uuid.uuid4().hex,
        "label": label,
        "timestamp": alarm_at.timestamp(),
    }
    updated_alarms = [*alarms, alarm]
    save_alarms(updated_alarms)
    alarms[:] = updated_alarms
    return label, alarm_at


async def alarm_clock(client, speaker, model, config):
    while True:
        now = time.time()
        due_alarms = [alarm for alarm in alarms if alarm["timestamp"] <= now]
        if due_alarms:
            remaining_alarms = [alarm for alarm in alarms if alarm["timestamp"] > now]
            try:
                save_alarms(remaining_alarms)
            except OSError as error:
                print("[alarm storage error]", error)
                await asyncio.sleep(5)
                continue

            alarms[:] = remaining_alarms
            for alarm in due_alarms:
                print("[alarm]", alarm["label"], flush=True)
                track_announcement(client, speaker, alarm["label"], model, config)
        await asyncio.sleep(1)


async def cancel_alarm_announcements():
    tasks = list(alarm_tasks)
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def reset_alarms():
    save_alarms([])
    alarms.clear()
    await cancel_alarm_announcements()
