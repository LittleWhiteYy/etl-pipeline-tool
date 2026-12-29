// 自动区分本地开发与线上生产环境的 API 域名
const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000"
    : "https://api-etl.ths01.ccwu.cc";

function etlApp() {
    return {
        files: [],
        loading: false,
        apiOnline: false,
        errorMsg: "",
        history: [],

        async init() {
            await this.checkHealth();
            await this.fetchHistory();
        },

        async checkHealth() {
            try {
                const res = await fetch(`${API_BASE_URL}/api/health`);
                this.apiOnline = res.ok;
            } catch {
                this.apiOnline = false;
            }
        },

        handleFiles(event) {
            this.files = Array.from(event.target.files);
            this.errorMsg = "";
        },

        async fetchHistory() {
            try {
                const res = await fetch(`${API_BASE_URL}/api/history`);
                if (res.ok) {
                    this.history = await res.json();
                }
            } catch (err) {
                console.error("获取历史失败:", err);
            }
        },

        async submitEtl() {
            if (this.files.length === 0) return;
            this.loading = true;
            this.errorMsg = "";

            const formData = new FormData();
            this.files.forEach(file => formData.append("files", file));

            try {
                const res = await fetch(`${API_BASE_URL}/api/etl/merge`, {
                    method: "POST",
                    body: formData
                });

                if (!res.ok) {
                    const errData = await res.json();
                    throw new Error(errData.detail || "处理失败");
                }

                // 触发浏览器下载合并后的 Excel
                const blob = await res.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "cleaned_merged_report.xlsx";
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);

                // 刷新 SQLite 历史记录
                await this.fetchHistory();
            } catch (err) {
                this.errorMsg = err.message;
            } finally {
                this.loading = false;
            }
        }
    };
}
