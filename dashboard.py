"""
Simple Flask dashboard for content review.
Human-in-the-loop interface for NHSE Content Pipeline
"""

from flask import Flask, render_template, request, jsonify
import sqlite3

app = Flask(__name__)
DB_PATH = 'pipeline.db'


@app.route('/')
def index():
    """Show all processed content."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        SELECT 
            pc.id,
            p.url,
            pc.category,
            ROUND(AVG(e.score), 1) as avg_score
        FROM processed_content pc
        JOIN pages p ON pc.page_id = p.id
        LEFT JOIN evaluations e ON pc.id = e.content_id
        GROUP BY pc.id
        ORDER BY avg_score DESC
    ''')

    content = cursor.fetchall()
    conn.close()

    return render_template('dashboard.html', content=content)


@app.route('/content/<int:content_id>')
def view_content(content_id):
    """View individual content with evaluations."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Get content
    cursor.execute('''
        SELECT pc.markdown, pc.category, p.url
        FROM processed_content pc
        JOIN pages p ON pc.page_id = p.id
        WHERE pc.id = ?
    ''', (content_id,))
    content = cursor.fetchone()

    # Get evaluations
    cursor.execute('''
        SELECT criterion, score, feedback 
        FROM evaluations 
        WHERE content_id = ?
    ''', (content_id,))
    evaluations = cursor.fetchall()

    conn.close()

    return render_template('content.html',
                         content_id=content_id,
                         markdown=content[0],
                         category=content[1],
                         url=content[2],
                         evaluations=evaluations)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)