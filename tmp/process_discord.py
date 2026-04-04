import json
import os
import re
from pathlib import Path

def clean_content(content):
    # Pattern for Discord mentions: <@!?ID> or <@&ID> or <#ID>
    content = re.sub(r'<@!?[0-9]+>', '', content)
    content = re.sub(r'<@&[0-9]+>', '', content)
    content = re.sub(r'<#[0-9]+>', '', content)
    
    # Pattern for URLs including encoded ones in magnet links
    content = re.sub(r'https?://[^\s]+', '', content)
    content = re.sub(r'http%3a%2f%2f[^\s&]+', '', content)
    content = re.sub(r'https%3a%2f%2f[^\s&]+', '', content)
    content = re.sub(r'magnet:\?[^\s]+', '', content)
    
    # Reduction of specific words if spammed consecutively
    target_words = ['nigga', 'nigger', 'ngr', 'nig']
    for word in target_words:
        # Regex to find consecutive occurrences of a word (case-insensitive)
        # We use a non-greedy repetition to catch them even if there are many
        p = re.compile(rf'\b({re.escape(word)})\b(\s+\1\b)+', re.IGNORECASE)
        content = p.sub(r'\1', content)
    
    # Clean up multiple spaces left behind
    content = re.sub(r' +', ' ', content).strip()
    return content

def process_discord_data(messages_dir, output_file):
    messages_dir = Path(messages_dir)
    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with open(output_file, 'w', encoding='utf-8') as f_out:
        for root, dirs, files in os.walk(messages_dir):
            if 'messages.json' in files:
                file_path = Path(root) / 'messages.json'
                try:
                    with open(file_path, 'r', encoding='utf-8') as f_in:
                        data = json.load(f_in)
                        for msg in data:
                            content = msg.get('Contents', '')
                            if content:
                                cleaned = clean_content(content)
                                if cleaned:
                                    f_out.write(cleaned + '\n')
                                    count += 1
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
    
    print(f"Processed {count} messages into {output_file}")

if __name__ == "__main__":
    messages_path = r"c:\Users\Admin\projects\rtkey\examples\custom\package\Messages"
    output_path = r"c:\Users\Admin\projects\rtkey\examples\corpora\discord.txt"
    process_discord_data(messages_path, output_path)
