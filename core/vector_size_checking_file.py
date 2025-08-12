import os
from .ocr_engine import generate_no


# Function to split the content into smaller chunks   max_size=40960
def split_text_into_chunks(text, max_size=40760):
    
    # Encode text to bytes to measure the size
    encoded_text = text.encode('utf-8')
    
    # Initialize a list to store the chunks
    chunks = []
    
    # Start splitting the text into chunks
    start = 0
    while start < len(encoded_text):
        end = start + max_size
        chunk = encoded_text[start:end]
        chunks.append(chunk.decode('utf-8', errors='ignore'))  # Decode back to string
        start = end  # Move to the next chunk
    
    return chunks


# Function to save the chunks to individual text files
def save_chunks_to_files(chunks, output_dir):
   
    # Create the directory if it doesn't exist
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Save each chunk as a separate file
    for i, chunk in enumerate(chunks):
        file_name = f"{output_dir}/chunk_{i+1}.txt"  # Naming each file
        with open(file_name, 'w', encoding='utf-8') as file:
            file.write(chunk)
        print(f"Saved chunk {i+1} to {file_name}")

# Main function to process the file and split it
def process_file(file_path, output_dir, max_size=20760):
    """
    Process the given file, split its content into smaller chunks, and save them to files.
    
    Args:
        file_path (str): Path to the input file to be split.
        output_dir (str): Directory where the chunk files will be saved.
        max_size (int): Maximum size of each chunk (default: 20760 bytes).
    
    Returns:
        str: Returns a message along with the path of the folder where chunks are saved.
    """
    # Read the file content
    with open(file_path, 'r', encoding='utf-8') as file:
        file_content = file.read()

    # Check if the content size exceeds the vector size limit
    if len(file_content.encode('utf-8')) <= max_size:
        return True  # The file is within the allowed size, no files will be created
    else:
        # Split the content into smaller chunks
        chunks = split_text_into_chunks(file_content, max_size)
        
        # Save the chunks to individual files
        save_chunks_to_files(chunks, output_dir)
        
        return output_dir




