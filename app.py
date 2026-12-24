from flask import Flask, render_template, jsonify, request, send_file
import pandas as pd
import os, io

app = Flask(__name__)
app.json.sort_keys = False

COLS = ["Case_ID", "Date", "State", "District", "Crime_Type",
        "Victim_Gender", "Victim_Age", "Status"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

def load_data():
    path = "uploads/current.csv"
    df = pd.read_csv(path if os.path.exists(path) else "data/cleaned_crime_data.csv")
    dates = pd.to_datetime(df["Date"], errors="coerce")
    df["Year"] = dates.dt.year.astype("Int64").astype(str)
    df["Month"] = dates.dt.month_name()
    df["Age_Group"] = pd.cut(pd.to_numeric(df["Victim_Age"], errors="coerce"),
                             bins=[0, 17, 30, 45, 60, 120],
                             labels=["0-17", "18-30", "31-45", "46-60", "61+"],
                             include_lowest=True)
    return df

def filtered():
    df = load_data()
    for column in ["State", "District", "Year", "Crime_Type"]:
        value = request.args.get(column)
        if value:
            df = df[df[column] == value]
    text = request.args.get("search")
    if text:
        found = df[COLS].astype(str).apply(
            lambda c: c.str.contains(text, case=False, regex=False))
        df = df[found.any(axis=1)]
    return df

def rows(df, n):
    return df[COLS].head(n).astype(object).fillna("").astype(str).to_dict(orient="records")

def summary(df):
    years = df[df["Year"] != "<NA>"]["Year"].value_counts().sort_index()
    trend = "Need 2 years"
    if len(years) > 1:
        change = (years.iloc[-1] - years.iloc[-2]) / years.iloc[-2] * 100
        trend = f"{change:+.1f}% ({years.index[-1]} vs {years.index[-2]})"
    return {
        "total": len(df),
        "solved": int((df["Status"] == "Solved").sum()),
        "pending": int((df["Status"] == "Pending").sum()),
        "top": df["Crime_Type"].mode()[0] if len(df) else "No data",
        "trend": trend,
    }

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/options")
def options():
    df = load_data()
    state = request.args.get("State")
    districts = df[df["State"] == state] if state else df
    return jsonify(
        State=sorted(df["State"].dropna().unique()),
        District=sorted(districts["District"].dropna().unique()),
        Year=sorted(df["Year"].unique()),
        Crime_Type=sorted(df["Crime_Type"].dropna().unique()),
    )

@app.route("/api/data")
def data():
    df = filtered()
    def count(column):
        return df[column].value_counts().to_dict()
    return jsonify(
        **summary(df),
        types=count("Crime_Type"),
        years=df["Year"].value_counts().sort_index().to_dict(),
        status=count("Status"),
        months=df["Month"].value_counts().reindex(MONTHS, fill_value=0).to_dict(),
        gender=count("Victim_Gender"),
        ages=df["Age_Group"].value_counts(sort=False).to_dict(),
        states=count("State"),
        districts=df["District"].value_counts().head(10).to_dict(),
        records=rows(df, 10),
                pending_types=df[df["Status"] == "Pending"]["Crime_Type"].value_counts().to_dict(),
    )

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if not file or not file.filename.lower().endswith((".csv", ".xlsx")):
        return jsonify(error="Choose a CSV or XLSX file"), 400
    is_csv = file.filename.lower().endswith(".csv")
    df = pd.read_csv(file) if is_csv else pd.read_excel(file)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        return jsonify(error="Missing columns: " + ", ".join(missing)), 400

    df = df[COLS].copy()
    for c in ["Case_ID", "State", "District", "Crime_Type", "Victim_Gender", "Status"]:
        df[c] = df[c].fillna("").astype(str).str.strip().replace("", "Unknown")
    df["Victim_Gender"] = df["Victim_Gender"].str.title()
    df["Status"] = df["Status"].str.title()
    df["Victim_Age"] = pd.to_numeric(df["Victim_Age"], errors="coerce")

    before = len(df)
    df = df.drop_duplicates()
    os.makedirs("uploads", exist_ok=True)
    df.to_csv("uploads/current.csv", index=False)
    return jsonify(message=f"{before - len(df)} duplicates removed. {len(df)} rows saved.",
                   preview=rows(df, 5))

@app.route("/report")
def report():
    df = filtered()
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        pd.DataFrame(summary(df).items(), columns=["KPI", "Value"]).to_excel(
            writer, sheet_name="Summary", index=False)
        df[COLS].to_excel(writer, sheet_name="Cases", index=False)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name="crime_report.xlsx")

if __name__ == "__main__":
    app.run(debug=True)