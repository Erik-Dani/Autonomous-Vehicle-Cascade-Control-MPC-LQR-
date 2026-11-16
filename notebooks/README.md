# Cuadernos de Jupyter

Cada cuaderno usa las funciones del proyecto (`src/`) y los archivos de configuración
(`configs/`) para explicar y probar una parte del sistema. Se pueden abrir directamente en
GitHub (se muestran con sus resultados) o ejecutar localmente:

```bash
pip install -r requirements.txt     # incluye JupyterLab
jupyter lab notebooks/
```

| Cuaderno | Contenido | Tiempo aprox. |
|---|---|---|
| [01_modelo_vehiculo](01_modelo_vehiculo.ipynb) | Modelo MuJoCo, interfaz con el vehículo, validación del modelo de bicicleta, calibración de η, pista | < 1 min |
| [02_lqr](02_lqr.ipynb) | Ganancia de Riccati, estabilidad, simulación, sensibilidad del canal de velocidad al retardo | < 1 min |
| [03_mpc](03_mpc.ipynb) | Dimensiones del NLP, horizonte predicho, simulación, penalización de variación, tiempo de cómputo | < 1 min |
| [04_cascada](04_cascada.ipynb) | Tabla de ganancias del LQI, MPC de velocidad en forma cerrada, límite de adherencia, simulación | < 1 min |
| [05_ruido_y_robustez](05_ruido_y_robustez.ipynb) | Gemelo digital: sensores, odometría, servo, planta, Monte Carlo de los tres controladores y ajuste del LQR | 4 min |
| [06_comparacion](06_comparacion.ipynb) | Comparación nominal, resultados en archivos de texto, línea de comandos, nominal frente a gemelo | 1 min |

GitHub Actions ejecuta todos los cuadernos en cada cambio (`pytest --nbmake notebooks/`), de
modo que el indicador *CI* del README garantiza que siguen funcionando.

Los resultados que escriben los cuadernos (carpeta `results/`) no se suben al repositorio.
