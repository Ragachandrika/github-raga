
import os
import re
import yaml
import json

HARNESS_DIR = "harness"
OUTPUT_DIR = ".github/workflows"


def safe_name(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value))
    return value.strip("-").lower() or "pipeline"


def convert_pipeline(file_path):

    with open(file_path, "r", encoding="utf-8") as f:
        pipeline = yaml.safe_load(f)

    if not isinstance(pipeline, dict):
        raise ValueError("Invalid Harness pipeline YAML")

    pipeline_data = pipeline.get("pipeline", {})
    pipeline_name = pipeline_data.get(
        "name", os.path.basename(file_path)
    )

    stages = pipeline_data.get("stages", [])

    jobs = {}
    previous_job = None
    unsupported = []

    for stage_item in stages:

        stage = stage_item.get("stage", {})

        stage_name = stage.get("name", "Stage")
        stage_id = safe_name(
            stage.get("identifier", stage_name)
        )

        steps = (
            stage.get("spec", {})
            .get("execution", {})
            .get("steps", [])
        )

        job_steps = [
            {
                "name": "Checkout Repository",
                "uses": "actions/checkout@v4"
            }
        ]

        for step_item in steps:

            step = step_item.get("step", {})

            if not step:
                unsupported.append(
                    f"{stage_name}: unsupported step structure"
                )
                continue

            step_type = step.get("type")
            step_name = step.get("name", step_type or "Step")
            spec = step.get("spec", {})

            command = None

            if step_type == "Run":
                command = spec.get("command")

            elif step_type == "ShellScript":
                command = (
                    spec.get("source", {})
                    .get("spec", {})
                    .get("script")
                )

            else:
                unsupported.append(
                    f"{stage_name}/{step_name}: {step_type}"
                )
                continue

            if command:
                job_steps.append({
                    "name": step_name,
                    "run": command
                })
            else:
                unsupported.append(
                    f"{stage_name}/{step_name}: missing script"
                )

        job = {
            "name": stage_name,
            "runs-on": ["self-hosted", "github-runner"],
            "steps": job_steps
        }

        if previous_job:
            job["needs"] = previous_job

        jobs[stage_id] = job
        previous_job = stage_id

    if not jobs:
        raise ValueError("No supported stages found")

    workflow = {
        "name": pipeline_name,
        "on": {
            "workflow_dispatch": {}
        },
        "jobs": jobs
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    output_file = os.path.join(
        OUTPUT_DIR,
        safe_name(pipeline_name) + ".yml"
    )

    with open(output_file, "w", encoding="utf-8") as f:
        yaml.safe_dump(
            workflow,
            f,
            sort_keys=False,
            allow_unicode=True
        )

    print(f"Converted: {file_path}")
    print(f"Generated: {output_file}")

    if unsupported:
        print("Unsupported steps:")
        for item in unsupported:
            print(f"  - {item}")

    return output_file


def main():

    if not os.path.isdir(HARNESS_DIR):
        print("Harness folder not found!")
        return

    files = []

    for root, _, filenames in os.walk(HARNESS_DIR):
        for filename in filenames:
            if filename.endswith((".yaml", ".yml")):
                files.append(os.path.join(root, filename))

    if not files:
        print("No Harness YAML files found!")
        return

    print(f"Found {len(files)} Harness pipeline(s)")

    success = 0

    for file_path in files:
        try:
            convert_pipeline(file_path)
            success += 1
        except Exception as e:
            print(f"FAILED: {file_path}: {e}")

    print("--------------------------------")
    print(f"Total pipelines: {len(files)}")
    print(f"Successfully converted: {success}")
    print(f"Failed: {len(files) - success}")


if __name__ == "__main__":
    main()
