import os
import pandas as pd

# Where your original datasets are
INPUT_FOLDER = "data/raw"

# Where converted CSV files will be saved
OUTPUT_FOLDER = "data/csv"

# Create output folder if it doesn't exist
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def load_file(file_path):
    """Load CSV, JSON, JSONL, or Parquet file."""

    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".csv":
        return pd.read_csv(file_path)

    elif extension == ".parquet":
        return pd.read_parquet(file_path)

    elif extension == ".json":
        try:
            return pd.read_json(file_path)
        except ValueError:
            # Some JSON files are actually JSON Lines
            return pd.read_json(file_path, lines=True)

    elif extension == ".jsonl":
        return pd.read_json(file_path, lines=True)

    else:
        return None


# Find every dataset file
for root, dirs, files in os.walk(INPUT_FOLDER):

    for filename in files:

        extension = os.path.splitext(filename)[1].lower()

        if extension not in [".csv", ".json", ".jsonl", ".parquet"]:
            continue

        input_path = os.path.join(root, filename)

        print(f"\nProcessing: {input_path}")

        try:
            # Load dataset
            df = load_file(input_path)

            if df is None:
                print("Skipped: unsupported format")
                continue

            # Find dataset folder name
            relative_path = os.path.relpath(
                input_path,
                INPUT_FOLDER
            )

            dataset_folder = os.path.dirname(relative_path)

            # Create matching output folder
            output_folder = os.path.join(
                OUTPUT_FOLDER,
                dataset_folder
            )

            os.makedirs(output_folder, exist_ok=True)

            # Remove original extension
            filename_without_extension = os.path.splitext(filename)[0]

            # CSV output path
            output_path = os.path.join(
                output_folder,
                filename_without_extension + ".csv"
            )

            # Save CSV
            df.to_csv(
                output_path,
                index=False
            )

            print(f"Rows: {len(df)}")
            print(f"Columns: {list(df.columns)}")
            print(f"Saved → {output_path}")

        except Exception as e:

            print(f"ERROR: {e}")


print("\n" + "=" * 60)
print("CONVERSION COMPLETE")
print("=" * 60)