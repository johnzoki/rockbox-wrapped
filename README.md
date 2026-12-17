# Rockbox Music Wrapped

A tool that creates a Spotify Wrapped-style HTML page from Rockbox `database_changelog.txt` files. Visualize your music listening habits with beautiful, interactive charts and top lists.

![Example of generated dashboard](https://placehold.co/800x600/0c0618/c6ff3a?text=Music+Dashboard+Preview)

## Features

- 📊 **Top Lists**: See your most listened artists, albums, and songs
- 🎵 **Ratings Visualization**: Bar chart showing your rating distribution (2-10)
- 📈 **Statistics**: Total songs listened and minutes of music consumed
- 🎨 **Beautiful Design**: Spotify Wrapped-inspired dark theme with smooth animations
- ⚡ **Efficient Processing**: Streams large changelog files line by line without loading everything into memory
- 📱 **Responsive**: Works great on both desktop and mobile devices

## Example Output

The generated dashboard includes:

- **Top 5-50 artists** by listening time (minutes)
- **Top 5-50 albums** by listening time (minutes)
- **Top 5-50 songs** by play count
- **Top rated albums** with average ratings
- **Ratings breakdown** showing your rating distribution
- **Rated vs. unrated song statistics**

## Usage

### Basic Usage

```bash
python3 music_dashboard.py database_changelog.txt
```

This will create `music_dashboard.html` and open it in your default browser.

### Advanced Options

```bash
# Specify custom output file
python3 music_dashboard.py database_changelog.txt -o my_dashboard.html

# Generate without opening in browser
python3 music_dashboard.py database_changelog.txt --no-open

# Both options combined
python3 music_dashboard.py database_changelog.txt -o output.html --no-open
```

## Getting Your Rockbox Database Changelog

1. Connect your Rockbox device to your computer
2. Navigate to the `.rockbox` directory on your device
3. Find the `database_changelog.txt` file
4. Copy it to your computer
5. Run this tool on the file

## Requirements

- Python 3.6+
- No external dependencies (uses only standard library)

## Disclaimer

⚠️ **Important Notice**: This code was created with the assistance of AI. While the tool functions as intended, users should be aware that the implementation was generated with AI help. Please review the code carefully before use and report any issues you might find.

## How It Works

The script processes your Rockbox database changelog by:

1. Streaming the file line by line (memory efficient)
2. Extracting metadata for each song (plays, rating, playtime, etc.)
3. Aggregating statistics for artists, albums, and songs
4. Building an interactive HTML dashboard with CSS Grid and JavaScript

### Definitions

- **Rated song**: Rating ≥ 2 (rating 1 = interlude, counted as neither)
- **Unrated song**: Rating = 0
- **Top rated album**: Sum of ratings / number of rated songs (minimum 3 rated songs required)
- **Minutes**: Based on Rockbox `playtime` (falls back to playcount × length)

## License

This project is provided as-is for personal use.

## Acknowledgments

- Inspired by Spotify Wrapped
- Uses Rockbox database format
- Design inspired by modern data visualization aesthetics
