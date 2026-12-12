"""课程任务 Excel 报表导出。"""
from __future__ import annotations

import io
from collections.abc import Mapping

import pandas as pd
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _sheet_title(value: str) -> str:
    for char in "[]:*?/\\":
        value = value.replace(char, "_")
    return (value.strip() or "任务清单")[:31]


def _display_frame(df: pd.DataFrame, display_columns: Mapping[str, str] | None) -> pd.DataFrame:
    return df.rename(columns=dict(display_columns or {})).copy()


def _write_sheets(
    writer: pd.ExcelWriter,
    sheets: Mapping[str, pd.DataFrame],
    display_columns: Mapping[str, str] | None,
) -> None:
    for requested_name, frame in sheets.items():
        sheet_name = _sheet_title(str(requested_name))
        view = _display_frame(frame, display_columns)
        view.to_excel(writer, sheet_name=sheet_name, index=False)
        worksheet = writer.sheets[sheet_name]
        for row in worksheet.iter_rows():
            for cell in row:
                if cell.data_type=="f": cell.data_type="s"
        for cell in worksheet[1]:
            cell.font = Font(bold=True)
        for index, column in enumerate(view.columns, start=1):
            values = [str(column)] + ["" if pd.isna(value) else str(value) for value in view[column]]
            worksheet.column_dimensions[get_column_letter(index)].width = min(
                max(max(map(len, values)) + 2, 10), 45
            )
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions


def tasks_to_excel_bytes(
    df: pd.DataFrame,
    sheet_name: str = "任务清单",
    display_columns: Mapping[str, str] | None = None,
) -> bytes:
    """把单个 DataFrame 转成带格式的 xlsx 字节流。"""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _write_sheets(writer, {sheet_name: df}, display_columns)
    return buffer.getvalue()


def build_excel_download(
    df: pd.DataFrame | Mapping[str, pd.DataFrame],
    filename: str,
    display_columns: Mapping[str, str] | None = None,
) -> tuple[bytes, str, str]:
    """返回可直接传给 st.download_button 的 data/file_name/mime 三元组。"""
    safe_filename = filename if filename.lower().endswith(".xlsx") else f"{filename}.xlsx"
    if isinstance(df, pd.DataFrame):
        data = tasks_to_excel_bytes(df, display_columns=display_columns)
    else:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            _write_sheets(writer, df, display_columns)
        data = buffer.getvalue()
    return data, safe_filename, EXCEL_MIME
