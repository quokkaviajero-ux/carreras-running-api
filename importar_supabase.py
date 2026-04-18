"""
Script para importar carreras 2026 a Supabase.
"""
import json
import os
import uuid

with open('carreras_2026.json', encoding='utf-8') as f:
    carreras = json.load(f)

print(f"Total carreras a importar: {len(carreras)}")

try:
    from supabase import create_client
    from dotenv import load_dotenv
    load_dotenv()

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        print("ERROR: Faltan SUPABASE_URL o SUPABASE_KEY en el .env")
        exit(1)

    client = create_client(url, key)

    # Eliminar duplicados por url_info
    vistos = set()
    registros = []
    for c in carreras:
        url_info = c.get("url_info", "")
        if url_info in vistos:
            continue
        vistos.add(url_info)
        registros.append({
            "id": str(uuid.uuid4()),
            "nombre": c["nombre"],
            "fecha": c["fecha"],
            "provincia": c.get("provincia", ""),
            "ciudad": c.get("ciudad", ""),
            "tipo": c.get("tipo", "Ruta"),
            "distancia": c.get("distancia", ""),
            "url_info": url_info,
            "url_inscripcion": c.get("url_inscripcion", ""),
            "source_web": c.get("source_web", "manual"),
            "federada": c.get("source_web", "").startswith("federacion"),
            "destacada": False,
        })

    print(f"Sin duplicados: {len(registros)}")

    batch_size = 20
    total_insertadas = 0
    for i in range(0, len(registros), batch_size):
        batch = registros[i:i+batch_size]
        resp = client.table("carreras").upsert(batch, on_conflict="url_info", ignore_duplicates=True).execute()
        insertadas = len(resp.data) if resp.data else 0
        total_insertadas += insertadas
        print(f"Lote {i//batch_size + 1}: {insertadas} carreras insertadas")

    print(f"\n✅ TOTAL INSERTADAS: {total_insertadas} de {len(registros)}")

except ImportError:
    print("Supabase no instalado.")
except Exception as e:
    print(f"ERROR: {e}")
