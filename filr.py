import os

def create_project_structure():
    """
    Creates the file and folder structure for a backend project.
    """
    base_dir = "backend"
    
    structure = {
        "app": {
            "__init__.py": None,
            "main.py": None,
            "db.py": None,
            "services": {
                "__init__.py": None,
                "roster.py": None,
                "absence.py": None
            },
            "routes": {
                "__init__.py": None,
                "absences.py": None,
                "flights.py": None
            },
            "schemas": {
                "__init__.py": None,
                "absence.py": None,
                "flight.py": None
            }
        },
        ".env": None,
        "requirements.txt": None
    }
    
    def create_tree(base_path, tree):
        for name, value in tree.items():
            path = os.path.join(base_path, name)
            if value is None:
                # It's a file
                with open(path, "w"):
                    pass
                print(f"Created file: {path}")
            else:
                # It's a directory
                os.makedirs(path, exist_ok=True)
                print(f"Created directory: {path}")
                create_tree(path, value)

    # Create the base directory if it doesn't exist
    os.makedirs(base_dir, exist_ok=True)
    
    # Start creating the structure
    create_tree(base_dir, structure)

if __name__ == "__main__":
    create_project_structure()