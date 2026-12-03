"""OmniBot-HSN 一键启动脚本。

用法：
    python run.py
启动后访问 http://127.0.0.1:8200
"""

from __future__ import annotations

import uvicorn

from omnibot_hsn.config import DEFAULT_CONFIG


def main() -> None:
    print("=" * 66)
    print("  OmniBot-HSN · 礼行智导 —— 人机交互与社交导航系统 v0.1.0")
    print(f"  产品落地页:               http://{DEFAULT_CONFIG.host}:{DEFAULT_CONFIG.port}/")
    print(f"  社交导航工作台:           http://{DEFAULT_CONFIG.host}:{DEFAULT_CONFIG.port}/console")
    print(f"  OpenAPI 接口文档:         http://{DEFAULT_CONFIG.host}:{DEFAULT_CONFIG.port}/docs")
    print("  引擎模式:                 近体学 + 社交代价地图 + 礼仪仲裁 (离线仿真)")
    print("=" * 66)

    uvicorn.run(
        "omnibot_hsn.server.app:app",
        host=DEFAULT_CONFIG.host,
        port=DEFAULT_CONFIG.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
