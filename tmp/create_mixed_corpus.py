import os
from pathlib import Path

def create_mixed_corpus(corpora_dir, output_file, weights, target_total_size_mb=10):
    corpora_dir = Path(corpora_dir)
    output_file = Path(output_file)
    target_total_size = target_total_size_mb * 1024 * 1024
    
    mixed_content = []
    
    for filename, weight in weights.items():
        file_path = corpora_dir / filename
        if not file_path.exists():
            print(f"Warning: {filename} not found, skipping.")
            continue
            
        target_size = int(target_total_size * weight)
        print(f"Processing {filename} (Weight: {weight*100}%, Target: {target_size/1024:.1f} KB)")
        
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        if not content:
            print(f"Warning: {filename} is empty.")
            continue
            
        # Byte-level scaling while trying to keep it as string
        # We use characters as proxy for bytes for simple text
        current_size = len(content.encode('utf-8'))
        
        if current_size >= target_size:
            # Sample from the beginning (could be random, but prefix is fine for this)
            # Find a newline near the target size to avoid splitting words
            target_char_idx = int(len(content) * (target_size / current_size))
            actual_sample = content[:target_char_idx]
            # Try to trim at the last newline
            last_newline = actual_sample.rfind('\n')
            if last_newline != -1:
                actual_sample = actual_sample[:last_newline+1]
            mixed_content.append(actual_sample)
        else:
            # Repeat to reach target size
            repeats = target_size // current_size
            remainder = target_size % current_size
            
            full_repeats = (content + '\n') * repeats
            
            # For the remainder, take a prefix
            remainder_char_idx = int(len(content) * (remainder / current_size))
            remainder_content = content[:remainder_char_idx]
            last_newline = remainder_content.rfind('\n')
            if last_newline != -1:
                remainder_content = remainder_content[:last_newline+1]
                
            mixed_content.append(full_repeats + remainder_content)

    # Combine all
    final_text = "".join(mixed_content)
    
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f_out:
        f_out.write(final_text)
        
    actual_size = os.path.getsize(output_file)
    print(f"Created {output_file} ({actual_size/1024/1024:.2f} MB)")

if __name__ == "__main__":
    weights = {
        "e6000.txt": 0.20,
        "discord.txt": 0.40,
        "wiki.txt": 0.10,
        "social.txt": 0.08,
        "cpp.txt": 0.08,
        "python.txt": 0.10,
        "js.txt": 0.03,
        "bash.txt": 0.01
    }
    
    corpora_path = r"c:\Users\Admin\projects\rtkey\examples\corpora"
    output_path = r"c:\Users\Admin\projects\rtkey\examples\corpora\mixed.txt"
    
    create_mixed_corpus(corpora_path, output_path, weights, target_total_size_mb=10)
