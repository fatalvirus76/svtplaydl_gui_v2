# SVTPlay-DL GUI V2

A feature-rich, cross-platform graphical user interface for the popular command-line video downloader `svtplay-dl`. This application provides a user-friendly way to manage video downloads, offering access to nearly all of `svtplay-dl`'s features without needing to use the terminal.

## Features

- **Download Queue:** Add multiple URLs to a queue. The application processes jobs sequentially or in parallel.
- **Queue Management:** Easily reorder, prioritize, deprioritize, and remove jobs from the queue.
- **Comprehensive Options:** Access a wide range of `svtplay-dl` settings through a tabbed interface, including:
    - **Basic:** Set output directory, filename format, and toggle options like creating subfolders or overwriting files.
    - **Quality & Format:** Specify video quality, resolution, preferred streaming method (DASH, HLS), and more.
    - **Subtitles:** Download subtitles, embed them, or download only the subtitle files.
    - **Advanced/Network:** Configure live stream recording, authentication, proxy settings, and bandwidth limits.
    - **Post-processing:** Control remuxing, merging, and execute custom external scripts after a successful download.
- **Download History:** Keep a record of completed, failed, and stopped downloads.
- **Retry Failed Jobs:** Quickly re-queue failed or stopped jobs from the history.
- **Watchlist:** Save URLs for later without immediately adding them to the download queue.
- **Real-time Logging:** View the live output from the `svtplay-dl` process for detailed feedback.
- **Configuration Management:** Save and load your complete settings configuration to a file.
- **Queue Persistence:** Save the current download queue to a file and load it back later.
- **Theming:** Choose from several built-in light and dark themes to customize the look and feel.

## Requirements

1.  **Python 3.x**
2.  **PyQt6:** The GUI toolkit used by the application.
    ```bash
    pip install PyQt6
    ```
3.  **svtplay-dl:** The core command-line tool. It must be installed and accessible in your system's PATH. Please refer to the official `svtplay-dl` installation instructions.

## Usage

1.  Ensure all requirements are installed.
    ```bash
    python main.py
    ```
4.  Enter one or more video URLs into the top input field.
5.  Adjust the settings in the tabs as needed.
6.  Click "Add" to add the URL(s) to the download queue. The download will start automatically.
