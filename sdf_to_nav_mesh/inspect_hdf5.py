import h5py
import sys
import os

def print_hdf5_item(name, obj):
    indent = "  " * (name.count('/') + 1)
    if isinstance(obj, h5py.Group):
        print(f"{indent}Group: {name}")
    elif isinstance(obj, h5py.Dataset):
        print(f"{indent}Dataset: {name} (shape: {obj.shape}, dtype: {obj.dtype})")
    
    # Print attributes
    for attr_name, attr_val in obj.attrs.items():
        print(f"{indent}  @ {attr_name}: {attr_val}")

def inspect_hdf5(file_path):
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} not found.")
        return

    print(f"Inspecting HDF5 file: {file_path}")
    try:
        with h5py.File(file_path, 'r') as f:
            f.visititems(print_hdf5_item)
            
            # Special check for root attributes
            if f.attrs:
                print("  Root Attributes:")
                for attr_name, attr_val in f.attrs.items():
                    print(f"    @ {attr_name}: {attr_val}")
    except Exception as e:
        print(f"Error reading HDF5 file: {e}")

def main():
    if len(sys.argv) < 2:
        print("Usage: inspect_h5 <h5_file>")
        sys.exit(1)
    
    inspect_hdf5(sys.argv[1])

if __name__ == "__main__":
    main()
