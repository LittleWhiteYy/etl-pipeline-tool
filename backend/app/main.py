import io 
from datetime import date
from typing import List, Optional

import pandas as pd 
from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlmodel import SQLModel, Field, Session, select

from app.database import init_db, get_session


# 1. 定义 SQLite 数据模型
class EtlTaskRecord(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    file_count: int
    total_rows: int
    status: str
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


app = FastAPI(title="多源报表 ETL API")

# 2. 严格配置 CORS 白名单（放行自定义前端域名与本地调试）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://etl.ths01.ccwu.cc",        # 前端地址
        "https://api-etl.ths01.ccwu.cc",    # 后端地址
        "http://localhost:8088",            # 本地调试地址
        "http://127.0.0.1:8088",            # 本地调试地址
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 3. 启动时调用：初始化本地 SQLite 数据库
@app.on_event("startup")
def on_startup():
    init_db()


# 4. 接口调用
@app.get("/api/health")
def health_check():
    return {"status": "OK", "service": "etl-backend"}

@app.get("/api/history", response_model=List[EtlTaskRecord])
def get_history(session: Session = Depends(get_session)):
    statement = select(EtlTaskRecord).order_by(EtlTaskRecord.id.desc()).limit(10)

@app.post("/api/etl/merge")
async def merge_reports(
    files: List[UploadFile] = File(...),
    session: Session = Depends(get_session)
):
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个 CSV 或 Excel 文件")

    dfs = []
    for file in files:
        content = await file.read()
        filename = file.filename.lower()
        try:
            if filename.endswith(".csv"):
                df = pd.read_csv(io.BytesIO(content))
            elif filename.endswith((".xlsx", ".xls")):
                df = pd.read_excel(io.BytesIO(content))
            else:
                raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file.filename}")
            # 基础 ETL 清洗逻辑：去除全空行、去除列名首尾空格、标记来源文件
            df.dropna(how="all", inplace=True)
            df.columns = [str(c).strip() for c in df.columns]
            df["__source_file"] = file.filename 
            dfs.append(df)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"解析 {file.filename} 失败: {str(exc)}")

    # 合并并去重
    merged_df = pd.concat(dfs, ignore_index=True).drop_duplicates()

    # 写入本地 SQLite 记录
    record = EtlTaskRecord(
        file_count=len(files),
        total_rows=len(merged_df),
        status="SUCCESS"
    )
    session.add(record)
    session.commit()

    # 导出为内存中的 Excel 文件流返回给前端下载
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        merged_df.to_excel(writer, index=False, sheet_name="Merged_Data")
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=cleaned_merged_report.xlsx"}
    )
