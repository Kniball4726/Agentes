"""Test unitario para verificar que al imprimir rótulos de un pedido de N bultos
se generen exactamente N etiquetas sin repetir hasta llenar la hoja A4.
"""
from pathlib import Path
import pypdf

from src.labels import generar_etiquetas_bultos_pdf
from src.orders import Pedido


def test_etiquetas_exactas_sin_repeticion(tmp_path: Path):
    """Verifica que un pedido de 2 bultos genere exactamente 2 etiquetas (1 de 2 y 2 de 2)."""
    p2 = Pedido(
        id=55,
        nota_pedido="REM-DOS-BULTOS",
        numero_pedido="5",
        cliente="Comercial Dos",
        bultos=2,
        logistica="Domicilio",
        armador="Lucas",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=False,
        articulos_descontados=10,
        resumen_items="10 un.",
        created_at="2026-10-30 12:00:00",
        estado="descontado",
    )
    pdf = generar_etiquetas_bultos_pdf(p2, tmp_path)
    reader = pypdf.PdfReader(str(pdf))
    assert len(reader.pages) == 1
    texto = reader.pages[0].extract_text()

    # Debe contener exactamente una vez "Caja 1/2" y una vez "Caja 2/2"
    assert texto.count("Caja 1/2") == 1
    assert texto.count("Caja 2/2") == 1
    assert "Comercial Dos" in texto
    assert "Pedido Nro 5" in texto
    assert "Remito REM-DOS-BULTOS" in texto


def test_etiquetas_agregado_concatena_nombre_cliente(tmp_path: Path):
    """Verifica que si el pedido es un agregado se concatene 'Agregado' al nombre del cliente."""
    from src.labels import generar_etiquetas_termicas_pdf

    # 1. Pedido normal (no agregado)
    p_normal = Pedido(
        id=60,
        nota_pedido="REM-100",
        numero_pedido="55",
        cliente="Distribuidora Norte",
        bultos=1,
        logistica="Expreso",
        armador="Lucas",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=False,
        articulos_descontados=5,
        resumen_items="5 un.",
        created_at="2026-10-30 12:00:00",
        estado="descontado",
    )
    pdf_normal_a4 = generar_etiquetas_bultos_pdf(p_normal, tmp_path)
    texto_a4_norm = pypdf.PdfReader(str(pdf_normal_a4)).pages[0].extract_text()
    assert "Distribuidora Norte" in texto_a4_norm
    assert "Agregado" not in texto_a4_norm

    # 2. Pedido agregado (debe concatenar 'Agregado')
    p_agregado = Pedido(
        id=61,
        nota_pedido="REM-101",
        numero_pedido="88",
        cliente="Ferretería San Martín",
        bultos=1,
        logistica="Expreso",
        armador="Lucas",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=True,
        articulos_descontados=2,
        resumen_items="2 un.",
        created_at="2026-10-30 12:00:00",
        estado="descontado",
    )
    pdf_a4_agregado = generar_etiquetas_bultos_pdf(p_agregado, tmp_path)
    texto_a4_agr = pypdf.PdfReader(str(pdf_a4_agregado)).pages[0].extract_text()
    texto_a4_agr_unido = " ".join(texto_a4_agr.split())
    assert "Ferretería San Martín" in texto_a4_agr_unido
    assert "Agregado Pedido Nro 88" in texto_a4_agr_unido
    assert "Remito REM-101" in texto_a4_agr_unido
    assert "Caja 1/1" in texto_a4_agr_unido

    # 3. Rótulo térmico conserva formato clásico y concatena 'Agregado'
    pdf_term_agregado = generar_etiquetas_termicas_pdf(p_agregado, tmp_path)
    texto_term = pypdf.PdfReader(str(pdf_term_agregado)).pages[0].extract_text()
    assert "Ferretería San Martín Agregado" in texto_term

    # 4. No debe duplicar 'Agregado' si el cliente ya contiene la palabra 'Agregado'
    p_ya_agregado = Pedido(
        id=62,
        nota_pedido="REM-102",
        numero_pedido="",
        cliente="Ferretería San Martín Agregado",
        bultos=1,
        logistica="Expreso",
        armador="Lucas",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=True,
        articulos_descontados=2,
        resumen_items="2 un.",
        created_at="2026-10-30 12:00:00",
        estado="descontado",
    )
    pdf_ya_agr = generar_etiquetas_bultos_pdf(p_ya_agregado, tmp_path)
    texto_ya_agr = pypdf.PdfReader(str(pdf_ya_agr)).pages[0].extract_text()
    texto_ya_agr_unido = " ".join(texto_ya_agr.split())
    assert "Ferretería San Martín" in texto_ya_agr_unido
    assert texto_ya_agr_unido.count("Agregado") == 1


def test_etiqueta_a4_hibrida_emision_retiro_y_ficha_operativa(tmp_path: Path):
    """Verifica el modelo híbrido Variante B con fecha de creación del pedido, retiro, logística, armador y guía."""
    p_con_guia = Pedido(
        id=70,
        nota_pedido="42145",
        numero_pedido="2",
        cliente="Ruben Blale",
        bultos=1,
        logistica="Expreso",
        armador="Lucas",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=True,
        articulos_descontados=8,
        resumen_items="8 un.",
        created_at="2026-11-18 09:35:00",
        estado="descontado",
        fecha_retiro="20/11/2026",
        numero_guia="0012-99881",
    )
    pdf_guia = generar_etiquetas_bultos_pdf(p_con_guia, tmp_path)
    reader_guia = pypdf.PdfReader(str(pdf_guia))
    assert len(reader_guia.pages) == 1
    txt = " ".join(reader_guia.pages[0].extract_text().split())

    assert "RÓTULO DE DESPACHO" in txt
    assert "Emisión: 18/11/2026 09:35" in txt
    assert "Ruben Blale" in txt
    assert "Agregado Pedido Nro 2" in txt
    assert "Remito 42145" in txt
    assert "Caja 1/1" in txt
    assert "Logística: Expreso" in txt
    assert "Retiro: 20/11/2026" in txt
    assert "Armador: Lucas" in txt
    assert "N° Guía: 0012-99881" in txt
    assert "CONTROL QR" in txt

    p_sin_guia = Pedido(
        id=71,
        nota_pedido="42146",
        numero_pedido="3",
        cliente="Comercial Sin Guia",
        bultos=1,
        logistica="Domicilio",
        armador="Marta",
        tipo_archivo="pdf",
        nombre_archivo="doc.pdf",
        agregado=False,
        articulos_descontados=3,
        resumen_items="3 un.",
        created_at="2026-11-19 14:05:00",
        estado="descontado",
        fecha_retiro="",
        numero_guia="",
    )
    pdf_sin_guia = generar_etiquetas_bultos_pdf(p_sin_guia, tmp_path)
    txt_sin = " ".join(pypdf.PdfReader(str(pdf_sin_guia)).pages[0].extract_text().split())

    assert "Emisión: 19/11/2026 14:05" in txt_sin
    assert "Retiro: Inmediato" in txt_sin
    assert "Logística: Domicilio" in txt_sin
    assert "Armador: Marta" in txt_sin
    assert "N° Guía:" not in txt_sin
