import sys
import traceback

with open("setup_debug.txt", "w", encoding="utf-8") as out:
    try:
        out.write("Starting setup_db execution...\n")
        import scripts.setup_db
        scripts.setup_db.setup()
        out.write("Finished setup_db execution successfully.\n")
    except Exception as e:
        out.write(f"Exception: {e}\n")
        traceback.print_exc(file=out)
