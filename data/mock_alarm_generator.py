#!/usr/bin/env python3
"""
模拟监护仪报警数据生成器
可按需生成更多模拟报警数据
"""

import json
import random
import argparse
from datetime import datetime, timedelta

ALARM_TYPES = ["心律不齐", "血压高", "血氧低"]

ALARM_LEVELS = [1, 2, 3]  # 1=低危, 2=中危, 3=高危

BED_IDS = [f"B{str(i).zfill(3)}" for i in range(101, 125)]

def generate_vitals(alarm_type, alarm_level):
    """根据报警类型和级别生成生命体征数据"""
    if alarm_type == "心律不齐":
        heart_rate = random.randint(90, 140) if alarm_level == 3 else \
                    random.randint(80, 120) if alarm_level == 2 else \
                    random.randint(70, 100)
        blood_pressure_systolic = random.randint(130, 160)
        blood_pressure_diastolic = random.randint(80, 100)
        oxygen_saturation = random.randint(85, 95)
    elif alarm_type == "血压高":
        heart_rate = random.randint(65, 85)
        blood_pressure_systolic = random.randint(155, 190) if alarm_level == 3 else \
                                  random.randint(145, 175) if alarm_level == 2 else \
                                  random.randint(135, 160)
        blood_pressure_diastolic = random.randint(95, 120) if alarm_level == 3 else \
                                   random.randint(85, 105) if alarm_level == 2 else \
                                   random.randint(80, 95)
        oxygen_saturation = random.randint(94, 99)
    else:  # 血氧低
        heart_rate = random.randint(70, 120)
        blood_pressure_systolic = random.randint(120, 145)
        blood_pressure_diastolic = random.randint(75, 90)
        oxygen_saturation = random.randint(75, 92) if alarm_level == 3 else \
                           random.randint(80, 90) if alarm_level == 2 else \
                           random.randint(85, 95)

    return {
        "heart_rate": heart_rate,
        "blood_pressure_systolic": blood_pressure_systolic,
        "blood_pressure_diastolic": blood_pressure_diastolic,
        "oxygen_saturation": oxygen_saturation
    }

def generate_alarm(alarm_id, base_time):
    """生成单条报警数据"""
    alarm_type = random.choice(ALARM_TYPES)
    alarm_level = random.choice(ALARM_LEVELS)
    duration_minutes = random.randint(1, 60)

    return {
        "id": alarm_id,
        "bed_id": random.choice(BED_IDS),
        "alarm_type": alarm_type,
        "alarm_level": alarm_level,
        "duration_minutes": duration_minutes,
        "vitals": generate_vitals(alarm_type, alarm_level),
        "timestamp": base_time.isoformat() + "Z"
    }

def generate_alarms(count=50, start_time=None):
    """生成多条报警数据"""
    if start_time is None:
        start_time = datetime(2026, 5, 15, 8, 10, 0)

    alarms = []
    current_time = start_time

    for i in range(1, count + 1):
        alarm_id = f"alarm_{str(i).zfill(3)}"
        alarm = generate_alarm(alarm_id, current_time)
        alarms.append(alarm)
        current_time += timedelta(minutes=random.randint(1, 3))

    return alarms

def main():
    parser = argparse.ArgumentParser(description="模拟监护仪报警数据生成器")
    parser.add_argument("-c", "--count", type=int, default=50, help="生成报警数量，默认50")
    parser.add_argument("-o", "--output", type=str, default=None, help="输出文件路径")
    parser.add_argument("--start-id", type=int, default=1, help="起始ID编号")

    args = parser.parse_args()

    alarms = generate_alarms(args.count)

    if args.start_id > 1:
        for i, alarm in enumerate(alarms):
            alarm["id"] = f"alarm_{str(args.start_id + i).zfill(3)}"

    output = json.dumps(alarms, ensure_ascii=False, indent=2)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"已生成 {len(alarms)} 条报警数据到 {args.output}")
    else:
        print(output)

if __name__ == "__main__":
    main()