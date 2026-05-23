import os
from flask import Flask, request, render_template_string, send_file, jsonify
from werkzeug.utils import secure_filename
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from io import BytesIO
import tempfile

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB máximo

# Función para convertir números a palabras (la misma que usamos antes)
def numero_a_palabras(numero):
    if numero == 0:
        return "CERO"
    
    unidades = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE"]
    especiales = ["", "ONCE", "DOCE", "TRECE", "CATORCE", "QUINCE", 
                  "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE"]
    decenas = ["", "DIEZ", "VEINTE", "TREINTA", "CUARENTA", "CINCUENTA",
               "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
    centenas = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS",
                "QUINIENTOS", "SEISCIENTOS", "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"]
    
    def convertir_grupo(n):
        if n == 0:
            return ""
        resultado = ""
        if n >= 100:
            if n == 100:
                resultado += "CIEN"
            else:
                resultado += centenas[n // 100]
            n %= 100
            if n > 0:
                resultado += " "
        if n >= 1:
            if n <= 9:
                resultado += unidades[n]
            elif n == 10:
                resultado += "DIEZ"
            elif n <= 15:
                resultado += especiales[n - 10]
            elif n <= 19:
                resultado += "DIECI" + unidades[n - 10].lower()
            elif n <= 29:
                resultado += "VEINTI" + unidades[n - 20].lower()
            else:
                dec = n // 10
                uni = n % 10
                if uni == 0:
                    resultado += decenas[dec]
                else:
                    resultado += decenas[dec] + " Y " + unidades[uni].lower()
        return resultado
    
    if numero < 1000:
        return convertir_grupo(numero)
    elif numero < 1000000:
        miles = numero // 1000
        resto = numero % 1000
        if miles == 1:
            resultado = "MIL"
        else:
            resultado = convertir_grupo(miles) + " MIL"
        if resto > 0:
            resultado += " " + convertir_grupo(resto)
        return resultado
    return str(numero)

def agregar_numero_pagina_buffer(pdf_file, posicion, tipo_numeracion):
    """Procesa el PDF y devuelve un buffer con el resultado"""
    try:
        reader = PdfReader(pdf_file)
        writer = PdfWriter()
        total_paginas = len(reader.pages)
        
        output_buffer = BytesIO()
        
        for i in range(total_paginas):
            packet = BytesIO()
            can = canvas.Canvas(packet, pagesize=A4)
            numero = i + 1
            
            if tipo_numeracion == 'solo_numeros':
                can.setFont("Helvetica", 12)
                can.drawString(posicion[0], posicion[1], str(numero))
            else:
                letras = numero_a_palabras(numero)
                can.setFont("Helvetica-Bold", 12)
                can.drawString(posicion[0], posicion[1] + 10, str(numero))
                can.setFont("Helvetica", 8)
                if len(letras) > 20:
                    can.setFont("Helvetica", 7)
                can.drawString(posicion[0], posicion[1] - 12, letras)
            
            can.save()
            packet.seek(0)
            numero_pagina_pdf = PdfReader(packet)
            pagina_original = reader.pages[i]
            pagina_original.merge_page(numero_pagina_pdf.pages[0])
            writer.add_page(pagina_original)
        
        writer.write(output_buffer)
        output_buffer.seek(0)
        return True, output_buffer, total_paginas
    except Exception as e:
        return False, str(e), 0

def obtener_posicion(opcion, ancho=595, alto=842):
    margen = 50
    if opcion == '1':
        return (ancho - margen - 50, alto - margen)
    elif opcion == '2':
        return (margen, alto - margen)
    elif opcion == '3':
        return (ancho - margen - 50, margen + 25)
    elif opcion == '4':
        return (margen, margen + 25)
    return None

# HTML de la interfaz
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Numerador de PDFs - Ottocorp</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 600px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        .header h1 { font-size: 28px; margin-bottom: 10px; }
        .header p { opacity: 0.9; font-size: 14px; }
        .content { padding: 30px; }
        .grupo { margin-bottom: 25px; }
        label {
            display: block;
            font-weight: 600;
            margin-bottom: 8px;
            color: #333;
            font-size: 14px;
        }
        select, input[type="file"] {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 14px;
            transition: all 0.3s;
        }
        select:focus, input[type="file"]:focus {
            outline: none;
            border-color: #667eea;
        }
        button {
            width: 100%;
            padding: 14px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s;
        }
        button:hover { transform: translateY(-2px); }
        button:disabled { opacity: 0.6; cursor: not-allowed; }
        .loading {
            display: none;
            text-align: center;
            margin-top: 20px;
            padding: 15px;
            background: #f0f0f0;
            border-radius: 10px;
            color: #667eea;
        }
        .error {
            display: none;
            margin-top: 20px;
            padding: 15px;
            background: #fee;
            border: 1px solid #fcc;
            border-radius: 10px;
            color: #c33;
            font-size: 14px;
        }
        .footer {
            background: #f8f9fa;
            padding: 20px;
            text-align: center;
            font-size: 12px;
            color: #666;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📄 Numerador de PDFs</h1>
            <p>Herramienta gratuita - Numeración automática para tus documentos</p>
        </div>
        <div class="content">
            <form id="pdfForm">
                <div class="grupo">
                    <label>📁 1. Selecciona tu archivo PDF</label>
                    <input type="file" id="pdfFile" name="file" accept=".pdf" required>
                </div>
                <div class="grupo">
                    <label>📍 2. Posición del número en la página</label>
                    <select id="posicion" name="posicion" required>
                        <option value="1">Superior derecha</option>
                        <option value="2">Superior izquierda</option>
                        <option value="3">Inferior derecha</option>
                        <option value="4">Inferior izquierda</option>
                    </select>
                </div>
                <div class="grupo">
                    <label>🔢 3. Tipo de numeración</label>
                    <select id="tipo" name="tipo" required>
                        <option value="solo_numeros">Solo números (1, 2, 3...)</option>
                        <option value="numeros_y_letras">Números y palabras (1 - UNO, 2 - DOS...)</option>
                    </select>
                </div>
                <button type="submit">🚀 Numerar y Descargar PDF</button>
            </form>
            <div id="loading" class="loading">
                <div>⏳ Procesando tu archivo...</div>
                <div style="font-size: 12px; margin-top: 10px;">Por favor espera, esto puede tomar unos segundos</div>
            </div>
            <div id="error" class="error"></div>
        </div>
        <div class="footer">
            <p>🔒 Tus archivos se procesan de forma segura y se eliminan automáticamente</p>
            <p>© 2024 Ottocorp - Herramienta gratuita para la comunidad</p>
        </div>
    </div>
    <script>
        document.getElementById('pdfForm').onsubmit = async function(e) {
            e.preventDefault();
            const loadingDiv = document.getElementById('loading');
            const errorDiv = document.getElementById('error');
            const submitBtn = this.querySelector('button');
            
            loadingDiv.style.display = 'block';
            errorDiv.style.display = 'none';
            submitBtn.disabled = true;
            
            const formData = new FormData(this);
            
            try {
                const response = await fetch('/procesar', { method: 'POST', body: formData });
                if (!response.ok) {
                    const errorText = await response.text();
                    throw new Error(errorText);
                }
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'documento_numerado.pdf';
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
            } catch (err) {
                errorDiv.style.display = 'block';
                errorDiv.innerHTML = '❌ Error: ' + err.message;
            } finally {
                loadingDiv.style.display = 'none';
                submitBtn.disabled = false;
            }
        };
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/procesar', methods=['POST'])
def procesar():
    if 'file' not in request.files:
        return "No se encontró el archivo", 400
    
    file = request.files['file']
    if file.filename == '':
        return "No se seleccionó ningún archivo", 400
    
    if not file.filename.lower().endswith('.pdf'):
        return "El archivo debe ser un PDF", 400
    
    posicion_opcion = request.form.get('posicion')
    tipo_numeracion = request.form.get('tipo')
    
    if not posicion_opcion or not tipo_numeracion:
        return "Faltan parámetros", 400
    
    coordenadas = obtener_posicion(posicion_opcion)
    if not coordenadas:
        return "Posición inválida", 400
    
    exito, resultado, total = agregar_numero_pagina_buffer(file, coordenadas, tipo_numeracion)
    
    if exito:
        return send_file(
            resultado,
            as_attachment=True,
            download_name=f'documento_numerado_{total}_paginas.pdf',
            mimetype='application/pdf'
        )
    else:
        return f"Error al procesar: {resultado}", 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)