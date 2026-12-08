
from repository_tools.tools import (
    get_project_structure,
    list_files,
    read_file,
)


def main():
    print("\n--- TEST 1: PROJECT STRUCTURE ---")
    structure = get_project_structure()
    print(structure)

    print("\n--- TEST 2: ROOT DIRECTORY ---")
    root_files = list_files(".")
    print(root_files)

    print("\n--- TEST 3: READ A SOURCE FILE ---")
    result = read_file("src/Controllers/ProductController.php")
    print(result)

    print("\n--- TEST 4: BLOCK SENSITIVE FILE ---")
    result = read_file(".env")
    print(result)

    print("\n--- TEST 5: BLOCK OUTSIDE REPOSITORY ---")
    result = read_file("../some-secret-file.txt")
    print(result)

    print("\n--- TEST 6: BLOCK DATA DIRECTORY ---")
    print(list_files("data"))

    print("\n--- TEST 7: BLOCK DATABASE FILE ---")
    print(read_file("database.sqlite"))

    print("\n--- TEST 8: BLOCK ABSOLUTE PATH ---")
    print(read_file("/etc/passwd"))

    print("\n--- TEST 9: BLOCK TRAVERSAL ---")
    print(read_file("../../.env"))


if __name__ == "__main__":
    main()
