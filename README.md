# Backend - Sistema de Calidad de Datos

## 🚀 Despliegue en Railway

### Configuración
1. **MongoDB Atlas**: Base de datos gratuita
2. **Railway**: Hosting del backend
3. **Variables de entorno**: Configurar en Railway

### Variables de Entorno Requeridas
```
MONGODB_URI=mongodb+srv://usuario:password@cluster.mongodb.net/calidad_datos
PORT=5000
```

### Endpoints Disponibles
- `GET /api/calidad-cartera` - Análisis de Cartera
- `GET /api/calidad-recaudo` - Análisis de Recaudo
- `GET /api/calidad-todos` - Análisis completo
- `POST /api/analizar-archivo` - Análisis de archivo Excel
- `GET /api/notificaciones` - Obtener notificaciones
- `POST /api/ejecutar-analisis` - Ejecutar análisis manual
- `GET /api/descargar-ejemplo` - Descargar archivo de ejemplo
- `GET /health` - Health check

### Instalación Local
```bash
pip install -r requirements.txt
python app.py
```

### Despliegue en Railway
1. Conectar repositorio GitHub
2. Configurar variables de entorno
3. Deploy automático
