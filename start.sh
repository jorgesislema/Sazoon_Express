#!/bin/bash
# Arranque del Space: agente en segundo plano (con reintento) y
# Streamlit en primer plano. Solo se imprimen lineas sin secretos.
echo "[sazon] starting agent (background) and screen on port 7860..."

(
    while true; do
        echo "[agent] starting..."
        python agent/agent.py
        echo "[agent] exited (code $?); restarting in 10 s..."
        sleep 10
    done
) &

streamlit run app.py --server.port 7860 --server.address 0.0.0.0 --server.headless true
