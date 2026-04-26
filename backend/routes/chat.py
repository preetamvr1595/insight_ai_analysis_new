from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import pandas as pd
import numpy as np
import sys, os, re
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.dataset_service import load_dataset, get_column_types, get_descriptive_stats

router = APIRouter()

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    file_id: str
    messages: List[Message]
    query: str

def analyze_query(query: str, df: pd.DataFrame, history: List[Message]) -> Dict[str, Any]:
    q = query.lower()
    col_types = get_column_types(df)
    numeric_cols = col_types["numeric"]
    cat_cols = col_types["categorical"]
    all_cols = df.columns.tolist()
    
    # Find referenced columns
    mentioned_cols = [c for c in all_cols if c.lower() in q]
    
    # Correlation
    if any(w in q for w in ["correlat", "relationship", "relate"]):
        if len(numeric_cols) >= 2:
            corr = df[numeric_cols].corr()
            pairs = []
            for i in range(len(corr.columns)):
                for j in range(i+1, len(corr.columns)):
                    v = corr.iloc[i,j]
                    if not np.isnan(v):
                        pairs.append((corr.columns[i], corr.columns[j], round(float(v),3)))
            pairs.sort(key=lambda x: abs(x[2]), reverse=True)
            top = pairs[:5]
            resp = "**Correlation Analysis**\n\nTop correlations found:\n"
            for a, b, v in top:
                strength = "strong" if abs(v) > 0.7 else "moderate" if abs(v) > 0.4 else "weak"
                direction = "positive" if v > 0 else "negative"
                resp += f"- **{a}** ↔ **{b}**: {v} ({strength} {direction})\n"
            col_a, col_b = (mentioned_cols[:2] + numeric_cols[:2])[:2]
            return {"text": resp, "chart": {"type": "heatmap", "data": {"cols": corr.columns.tolist(), "matrix": corr.values.tolist()}}}
        return {"text": "Not enough numeric columns for correlation analysis."}
    
    # Average / Mean
    if any(w in q for w in ["average", "mean", "avg"]):
        cols = mentioned_cols if mentioned_cols else numeric_cols[:5]
        cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
        if not cols:
            return {"text": "No numeric columns found to compute mean."}
        result = {c: round(float(df[c].mean()), 3) for c in cols if not np.isnan(df[c].mean())}
        resp = "**Mean Values**\n\n" + "\n".join([f"- {k}: **{v}**" for k,v in result.items()])
        return {"text": resp, "table": {"columns": ["Column", "Mean"], "rows": [[k,v] for k,v in result.items()]}}
    
    # Top N
    top_match = re.search(r'top\s*(\d+)', q)
    if top_match:
        n = int(top_match.group(1))
        sort_col = mentioned_cols[0] if mentioned_cols else (numeric_cols[0] if numeric_cols else None)
        if sort_col:
            top_df = df.nlargest(n, sort_col) if pd.api.types.is_numeric_dtype(df[sort_col]) else df.head(n)
            cols_show = all_cols[:6]
            rows = top_df[cols_show].fillna("").astype(str).values.tolist()
            return {"text": f"**Top {n} records by {sort_col}**", "table": {"columns": cols_show, "rows": rows}}
    
    # Distribution / Histogram
    if any(w in q for w in ["distribution", "histogram", "spread", "plot", "chart", "visualiz", "show"]):
        col = mentioned_cols[0] if mentioned_cols else (numeric_cols[0] if numeric_cols else None)
        if col and pd.api.types.is_numeric_dtype(df[col]):
            counts, edges = np.histogram(df[col].dropna(), bins=20)
            labels = [f"{edges[i]:.1f}" for i in range(len(counts))]
            return {"text": f"**Distribution of {col}**\n\nShowing histogram for `{col}` ({df[col].count()} non-null values).",
                    "chart": {"type": "bar", "data": {"labels": labels, "values": counts.tolist(), "title": f"Distribution of {col}"}}}
        elif col:
            counts = df[col].value_counts().head(15)
            return {"text": f"**Value Counts for {col}**",
                    "chart": {"type": "bar", "data": {"labels": counts.index.astype(str).tolist(), "values": counts.values.tolist(), "title": col}}}
    
    # Missing values
    if any(w in q for w in ["missing", "null", "nan", "empty"]):
        missing = df.isnull().sum()
        missing = missing[missing > 0]
        if missing.empty:
            return {"text": "No missing values found in the dataset."}
        rows = [[col, int(v), f"{round(v/len(df)*100,1)}%"] for col, v in missing.items()]
        return {"text": f"**Missing Values Report**\n\nTotal missing: {int(df.isnull().sum().sum())}",
                "table": {"columns": ["Column", "Missing Count", "Percentage"], "rows": rows}}
    
    # Outliers
    if any(w in q for w in ["outlier", "anomaly", "extreme"]):
        col = mentioned_cols[0] if mentioned_cols else (numeric_cols[0] if numeric_cols else None)
        if col and pd.api.types.is_numeric_dtype(df[col]):
            series = df[col].dropna()
            Q1, Q3 = series.quantile(0.25), series.quantile(0.75)
            IQR = Q3 - Q1
            outliers = series[(series < Q1 - 1.5*IQR) | (series > Q3 + 1.5*IQR)]
            return {"text": f"**Outlier Detection for {col}**\n\n- Outliers found: **{len(outliers)}**\n- Lower bound: {round(float(Q1-1.5*IQR),2)}\n- Upper bound: {round(float(Q3+1.5*IQR),2)}"}
    
    # Statistics
    if any(w in q for w in ["statistic", "describe", "std", "deviation", "min", "max", "median"]):
        col = mentioned_cols[0] if mentioned_cols else (numeric_cols[0] if numeric_cols else None)
        if col and pd.api.types.is_numeric_dtype(df[col]):
            s = df[col].describe()
            rows = [[k, round(float(v),3)] for k,v in s.items()]
            return {"text": f"**Statistics for {col}**", "table": {"columns": ["Statistic", "Value"], "rows": rows}}
    
    # Filter / show where
    if any(w in q for w in ["filter", "where", "show me", "students with", "records where", "above", "below", "greater", "less"]):
        col = mentioned_cols[0] if mentioned_cols else (numeric_cols[0] if numeric_cols else None)
        num_match = re.search(r'(\d+(?:\.\d+)?)', q)
        if col and num_match:
            threshold = float(num_match.group(1))
            op = "greater" if any(w in q for w in ["above", "greater", "more than", "over"]) else "less"
            if op == "greater":
                filtered = df[df[col] > threshold]
            else:
                filtered = df[df[col] < threshold]
            cols_show = all_cols[:6]
            rows = filtered[cols_show].head(20).fillna("").astype(str).values.tolist()
            return {"text": f"**Filter: {col} {'>' if op == 'greater' else '<'} {threshold}**\n\nFound **{len(filtered)}** records.",
                    "table": {"columns": cols_show, "rows": rows}}
    
    # Default: dataset info
    resp = f"**Dataset Overview**\n\n"
    resp += f"- **Rows**: {len(df):,}\n"
    resp += f"- **Columns**: {len(df.columns)}\n"
    resp += f"- **Numeric columns**: {', '.join(numeric_cols[:5]) if numeric_cols else 'None'}\n"
    resp += f"- **Categorical columns**: {', '.join(cat_cols[:5]) if cat_cols else 'None'}\n\n"
    resp += "Try asking:\n- 'What is the average marks?'\n- 'Show top 10 students'\n- 'Show correlation matrix'\n- 'Plot distribution of score'"
    return {"text": resp}

@router.post("/chat")
def chat_with_dataset(req: ChatRequest):
    df = load_dataset(req.file_id)
    if df is None:
        raise HTTPException(404, "Dataset not found.")
    result = analyze_query(req.query, df, req.messages)
    return result

@router.get("/chat/{file_id}/columns")
def get_columns(file_id: str):
    df = load_dataset(file_id)
    if df is None:
        raise HTTPException(404, "Dataset not found.")
    col_types = get_column_types(df)
    return {"columns": df.columns.tolist(), "column_types": col_types, "rows": len(df)}
