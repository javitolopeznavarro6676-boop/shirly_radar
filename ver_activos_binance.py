# -*- coding: utf-8 -*-
import urllib.request, json, os

def listar_activos():
    print("Conectando con Binance para traer la lista completa...\n")
    try:
        url = "https://api.binance.com/api/v3/ticker/24hr"
        with urllib.request.urlopen(url, timeout=5) as response:
            data = json.loads(response.read().decode())
            
            # Filtramos solo las que terminan en USDT y están activas
            activos = [item['symbol'] for item in data if item['symbol'].endswith('USDT')]
            activos.sort() # Ordenar de la A a la Z

            print(f"He encontrado {len(activos)} activos en USDT:")
            print("-" * 50)
            
            # Los mostramos en columnas para que no ocupen tanto
            for i in range(0, len(activos), 5):
                fila = activos[i:i+5]
                print(" | ".join(f"{a:<12}" for a in fila))
                
            print("-" * 50)
            print(f"\nTotal: {len(activos)} activos disponibles.")
    except Exception as e:
        print(f"Error al conectar: {e}")

if __name__ == "__main__":
    listar_activos()
    input("\nPresiona ENTER para cerrar...")