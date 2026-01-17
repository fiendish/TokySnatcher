# GalaxySnatcher 🤫

> Snatch audiobooks from GalaxyAudiobook 😈

## Installation

1. Open terminal, then run:

    ```shell
    pip install galaxysnatcher
    ```

    or

    ```shell
    pip install git+https://github.com/dqbd/GalaxySnatcher.git
    ```

2. Run GalaxySnatcher

    ```sh
    galaxysnatcher
    ```

## Usage

- In command line invoke `-h` for help:

    ```shell
    galaxysnatcher -h
    ```

- Invoke `-d` or `--directory` to add a custom directory

    ```shell
    galaxysnatcher -d "C:\Users\User\Music"
    ```

> [!NOTE]
>
> - By default, GalaxySnatcher saves audiobooks to your system's Music folder in an "Audiobooks" subfolder (e.g., `C:\Users\User\Music\Audiobooks\` on Windows)
> - Use `-d` or `--directory` to specify a custom location
>

## Features

- Download audiobooks from galaxyaudiobook.com
- Search for audiobooks by title
- Progress bars for download tracking
- Concurrent chapter downloads for faster performance
- Organized folder structure (Author/Book/Chapters)

## Requirements

- Python 3.9 or higher
- ffmpeg (required for audio processing)

## Example

```shell
# Interactive mode (default)
galaxysnatcher

# Search for a book
galaxysnatcher -s "count of monte cristo"

# Download from URL
galaxysnatcher -u "https://galaxyaudiobook.com/the-count-of-monte-cristo/"

# Verbose mode
galaxysnatcher -v
```

## License

MIT
