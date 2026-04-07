import os,time 
from github import Github 
g = Github("%TOKEN%") 
repo = g.get_repo("javitolopeznavarro6676-boop/shirly_radar") 
for root, dirs, files in os.walk(r"C:\Users\pp\Desktop\Shirly_Alertas_PC"): 
    if ".git" in root: continue 
    for f in files: 
        if f == "subir_shirly.py": continue 
        p_l = os.path.join(root, f) 
        p_g = os.path.relpath(p_l, r"C:\Users\pp\Desktop\Shirly_Alertas_PC").replace("\\", "/") 
        with open(p_l, "rb") as file_data: 
            content = file_data.read() 
            try: 
                try: 
                    old = repo.get_contents(p_g) 
                    repo.update_file(p_g, "Update", content, old.sha) 
                    print(f"OK: {p_g}") 
                except: 
                    repo.create_file(p_g, "New", content) 
                    print(f"NUEVO: {p_g}") 
                time.sleep(0.1) 
            except Exception as e: print(f"Error: {e}")
