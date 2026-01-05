"""
DocuMind Quiz - Exam HTML Generator Service
生成可離線使用的試卷 HTML
"""
import logging
from typing import List
from sqlalchemy.orm import Session

from app.models.exam import Exam, ExamQuestion

logger = logging.getLogger(__name__)


async def generate_exam_html(exam_id: int, db: Session) -> str:
    """
    生成試卷 HTML 檔案
    
    包含互動式作答、交卷評分、錯題整理功能
    """
    exam = db.query(Exam).filter(Exam.id == exam_id).first()
    
    if not exam:
        raise ValueError("試卷不存在")
    
    # 取得題目
    exam_questions = db.query(ExamQuestion).filter(
        ExamQuestion.exam_id == exam_id
    ).order_by(ExamQuestion.question_order).all()
    
    # 準備題目資料
    questions_js = []
    for eq in exam_questions:
        q = eq.question
        questions_js.append({
            "id": q.id,
            "order": eq.question_order,
            "question": q.question_text,
            "options": {
                "A": q.option_a,
                "B": q.option_b,
                "C": q.option_c,
                "D": q.option_d
            },
            "correct": q.correct_answer.value,
            "explanation": q.explanation or "無解析"
        })
    
    import json
    questions_json = json.dumps(questions_js, ensure_ascii=False, indent=2)
    
    html_content = f'''<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{exam.title} - DocuMind Quiz</title>
    <style>
        :root {{
            --primary: #667eea;
            --primary-dark: #5a67d8;
            --secondary: #764ba2;
            --success: #48bb78;
            --danger: #f56565;
            --warning: #ed8936;
            --light: #f7fafc;
            --dark: #2d3748;
            --gradient: linear-gradient(135deg, var(--primary) 0%, var(--secondary) 100%);
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', 'PingFang SC', 'Microsoft JhengHei', sans-serif;
            background: var(--light);
            min-height: 100vh;
            display: flex;
        }}
        
        /* 左側題號欄 */
        .sidebar {{
            width: 80px;
            background: white;
            border-right: 1px solid #e2e8f0;
            padding: 20px 10px;
            position: fixed;
            height: 100vh;
            overflow-y: auto;
            z-index: 100;
        }}
        
        .sidebar h3 {{
            font-size: 12px;
            color: var(--dark);
            margin-bottom: 15px;
            text-align: center;
        }}
        
        .question-nav {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        
        .question-nav-item {{
            width: 50px;
            height: 50px;
            border-radius: 10px;
            border: 2px solid #e2e8f0;
            background: white;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.3s ease;
            margin: 0 auto;
        }}
        
        .question-nav-item:hover {{
            border-color: var(--primary);
            color: var(--primary);
        }}
        
        .question-nav-item.active {{
            background: var(--gradient);
            border-color: var(--primary);
            color: white;
        }}
        
        .question-nav-item.answered {{
            background: var(--success);
            border-color: var(--success);
            color: white;
        }}
        
        .question-nav-item.wrong {{
            background: var(--danger);
            border-color: var(--danger);
            color: white;
        }}
        
        .question-nav-item.correct {{
            background: var(--success);
            border-color: var(--success);
            color: white;
        }}
        
        /* 主內容區 */
        .main-content {{
            margin-left: 80px;
            flex: 1;
            padding: 30px;
            max-width: 900px;
        }}
        
        /* 頂部資訊 */
        .exam-header {{
            background: var(--gradient);
            color: white;
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.3);
        }}
        
        .exam-header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}
        
        .exam-info {{
            display: flex;
            gap: 30px;
            font-size: 14px;
            opacity: 0.9;
        }}
        
        /* 題目卡片 */
        .question-card {{
            background: white;
            border-radius: 15px;
            padding: 30px;
            margin-bottom: 20px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.08);
            display: none;
        }}
        
        .question-card.active {{
            display: block;
            animation: fadeIn 0.3s ease;
        }}
        
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        
        .question-number {{
            font-size: 14px;
            color: var(--primary);
            font-weight: 600;
            margin-bottom: 15px;
        }}
        
        .question-text {{
            font-size: 18px;
            line-height: 1.8;
            color: var(--dark);
            margin-bottom: 25px;
        }}
        
        /* 選項 */
        .options {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        
        .option {{
            padding: 15px 20px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            cursor: pointer;
            transition: all 0.3s ease;
            display: flex;
            align-items: center;
            gap: 15px;
        }}
        
        .option:hover {{
            border-color: var(--primary);
            background: rgba(102, 126, 234, 0.05);
        }}
        
        .option.selected {{
            border-color: var(--primary);
            background: rgba(102, 126, 234, 0.1);
        }}
        
        .option.correct {{
            border-color: var(--success);
            background: rgba(72, 187, 120, 0.1);
        }}
        
        .option.wrong {{
            border-color: var(--danger);
            background: rgba(245, 101, 101, 0.1);
        }}
        
        .option-label {{
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background: #e2e8f0;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 600;
            font-size: 14px;
        }}
        
        .option.selected .option-label {{
            background: var(--primary);
            color: white;
        }}
        
        .option.correct .option-label {{
            background: var(--success);
            color: white;
        }}
        
        .option.wrong .option-label {{
            background: var(--danger);
            color: white;
        }}
        
        /* 解析區 */
        .explanation {{
            margin-top: 20px;
            padding: 20px;
            background: #f0fff4;
            border-radius: 10px;
            border-left: 4px solid var(--success);
            display: none;
        }}
        
        .explanation.show {{
            display: block;
        }}
        
        .explanation h4 {{
            color: var(--success);
            margin-bottom: 10px;
        }}
        
        /* 導航按鈕 */
        .nav-buttons {{
            display: flex;
            justify-content: space-between;
            margin-top: 30px;
        }}
        
        .btn {{
            padding: 12px 30px;
            border-radius: 10px;
            border: none;
            cursor: pointer;
            font-size: 16px;
            font-weight: 600;
            transition: all 0.3s ease;
        }}
        
        .btn-primary {{
            background: var(--gradient);
            color: white;
        }}
        
        .btn-primary:hover {{
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }}
        
        .btn-outline {{
            background: white;
            border: 2px solid var(--primary);
            color: var(--primary);
        }}
        
        .btn-outline:hover {{
            background: var(--primary);
            color: white;
        }}
        
        .btn-danger {{
            background: var(--danger);
            color: white;
        }}
        
        .btn:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        
        /* 結果頁面 */
        .result-container {{
            display: none;
        }}
        
        .result-container.show {{
            display: block;
        }}
        
        .result-card {{
            background: white;
            border-radius: 15px;
            padding: 40px;
            text-align: center;
            box-shadow: 0 4px 15px rgba(0,0,0,0.08);
        }}
        
        .score-circle {{
            width: 150px;
            height: 150px;
            border-radius: 50%;
            background: var(--gradient);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            margin: 0 auto 30px;
            color: white;
        }}
        
        .score-number {{
            font-size: 48px;
            font-weight: 700;
        }}
        
        .score-label {{
            font-size: 14px;
            opacity: 0.9;
        }}
        
        /* 錯題區 */
        .wrong-questions {{
            margin-top: 40px;
            text-align: left;
        }}
        
        .wrong-questions h3 {{
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid var(--danger);
            color: var(--danger);
        }}
        
        .wrong-item {{
            background: #fff5f5;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            border-left: 4px solid var(--danger);
        }}
        
        /* 下載按鈕 */
        .download-section {{
            margin-top: 30px;
        }}
    </style>
</head>
<body>
    <!-- 左側題號欄 -->
    <div class="sidebar">
        <h3>題號</h3>
        <div class="question-nav" id="questionNav"></div>
    </div>
    
    <!-- 主內容區 -->
    <div class="main-content">
        <!-- 試卷資訊 -->
        <div class="exam-header">
            <h1>{exam.title}</h1>
            <div class="exam-info">
                <span>📝 共 {exam.total_questions} 題</span>
                <span>⏱️ 不限時</span>
                <span>🎯 DocuMind Quiz</span>
            </div>
        </div>
        
        <!-- 題目容器 -->
        <div id="questionsContainer"></div>
        
        <!-- 導航按鈕 -->
        <div class="nav-buttons" id="navButtons">
            <button class="btn btn-outline" id="prevBtn" onclick="prevQuestion()">上一題</button>
            <button class="btn btn-danger" id="submitBtn" onclick="submitExam()">交卷</button>
            <button class="btn btn-primary" id="nextBtn" onclick="nextQuestion()">下一題</button>
        </div>
        
        <!-- 結果頁面 -->
        <div class="result-container" id="resultContainer">
            <div class="result-card">
                <div class="score-circle">
                    <span class="score-number" id="scoreNumber">0</span>
                    <span class="score-label">分數</span>
                </div>
                <h2 id="resultMessage">測驗完成！</h2>
                <p id="resultDetail"></p>
                
                <div class="wrong-questions" id="wrongQuestions">
                    <h3>❌ 錯題整理</h3>
                    <div id="wrongList"></div>
                </div>
                
                <div class="download-section">
                    <button class="btn btn-primary" onclick="downloadWrongQuestions()">📥 下載錯題</button>
                    <button class="btn btn-outline" onclick="location.reload()">🔄 重新作答</button>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // 題目資料
        const questions = {questions_json};
        
        let currentQuestion = 0;
        let answers = {{}};
        let submitted = false;
        
        // 初始化
        function init() {{
            renderQuestionNav();
            renderQuestions();
            showQuestion(0);
        }}
        
        // 渲染題號導航
        function renderQuestionNav() {{
            const nav = document.getElementById('questionNav');
            nav.innerHTML = questions.map((q, idx) => `
                <div class="question-nav-item" id="nav-${{idx}}" onclick="showQuestion(${{idx}})">
                    ${{idx + 1}}
                </div>
            `).join('');
        }}
        
        // 渲染題目
        function renderQuestions() {{
            const container = document.getElementById('questionsContainer');
            container.innerHTML = questions.map((q, idx) => `
                <div class="question-card" id="question-${{idx}}">
                    <div class="question-number">第 ${{idx + 1}} 題 / 共 ${{questions.length}} 題</div>
                    <div class="question-text">${{q.question}}</div>
                    <div class="options">
                        ${{['A', 'B', 'C', 'D'].map(opt => `
                            <div class="option" id="opt-${{idx}}-${{opt}}" onclick="selectOption(${{idx}}, '${{opt}}')">
                                <span class="option-label">${{opt}}</span>
                                <span class="option-text">${{q.options[opt]}}</span>
                            </div>
                        `).join('')}}
                    </div>
                    <div class="explanation" id="explanation-${{idx}}">
                        <h4>✅ 答案解析</h4>
                        <p><strong>正確答案：${{q.correct}}</strong></p>
                        <p>${{q.explanation}}</p>
                    </div>
                </div>
            `).join('');
        }}
        
        // 顯示指定題目
        function showQuestion(idx) {{
            document.querySelectorAll('.question-card').forEach(card => card.classList.remove('active'));
            document.querySelectorAll('.question-nav-item').forEach(nav => nav.classList.remove('active'));
            
            document.getElementById(`question-${{idx}}`).classList.add('active');
            document.getElementById(`nav-${{idx}}`).classList.add('active');
            
            currentQuestion = idx;
            updateNavButtons();
        }}
        
        // 選擇選項
        function selectOption(qIdx, opt) {{
            if (submitted) return;
            
            // 移除之前的選擇
            document.querySelectorAll(`#question-${{qIdx}} .option`).forEach(o => o.classList.remove('selected'));
            
            // 標記新選擇
            document.getElementById(`opt-${{qIdx}}-${{opt}}`).classList.add('selected');
            
            // 記錄答案
            answers[qIdx] = opt;
            
            // 更新導航狀態
            document.getElementById(`nav-${{qIdx}}`).classList.add('answered');
        }}
        
        // 上一題
        function prevQuestion() {{
            if (currentQuestion > 0) {{
                showQuestion(currentQuestion - 1);
            }}
        }}
        
        // 下一題
        function nextQuestion() {{
            if (currentQuestion < questions.length - 1) {{
                showQuestion(currentQuestion + 1);
            }}
        }}
        
        // 更新導航按鈕狀態
        function updateNavButtons() {{
            document.getElementById('prevBtn').disabled = currentQuestion === 0;
            document.getElementById('nextBtn').disabled = currentQuestion === questions.length - 1;
        }}
        
        // 交卷
        function submitExam() {{
            const answeredCount = Object.keys(answers).length;
            if (answeredCount < questions.length) {{
                if (!confirm(`您還有 ${{questions.length - answeredCount}} 題未作答，確定要交卷嗎？`)) {{
                    return;
                }}
            }}
            
            submitted = true;
            
            // 計算分數
            let correct = 0;
            const wrongList = [];
            
            questions.forEach((q, idx) => {{
                const userAnswer = answers[idx];
                const isCorrect = userAnswer === q.correct;
                
                if (isCorrect) {{
                    correct++;
                    document.getElementById(`nav-${{idx}}`).classList.add('correct');
                    document.getElementById(`opt-${{idx}}-${{q.correct}}`).classList.add('correct');
                }} else {{
                    document.getElementById(`nav-${{idx}}`).classList.add('wrong');
                    if (userAnswer) {{
                        document.getElementById(`opt-${{idx}}-${{userAnswer}}`).classList.add('wrong');
                    }}
                    document.getElementById(`opt-${{idx}}-${{q.correct}}`).classList.add('correct');
                    
                    wrongList.push({{
                        ...q,
                        userAnswer: userAnswer || '未作答',
                        index: idx
                    }});
                }}
                
                // 顯示解析
                document.getElementById(`explanation-${{idx}}`).classList.add('show');
            }});
            
            // 顯示結果
            const percentage = Math.round((correct / questions.length) * 100);
            document.getElementById('scoreNumber').textContent = percentage;
            document.getElementById('resultDetail').textContent = 
                `答對 ${{correct}} 題，答錯 ${{questions.length - correct}} 題`;
            
            // 渲染錯題
            if (wrongList.length > 0) {{
                document.getElementById('wrongList').innerHTML = wrongList.map(w => `
                    <div class="wrong-item">
                        <p><strong>第 ${{w.index + 1}} 題：</strong>${{w.question}}</p>
                        <p>您的答案：<span style="color: #f56565;">${{w.userAnswer}}</span></p>
                        <p>正確答案：<span style="color: #48bb78;">${{w.correct}}</span></p>
                        <p>解析：${{w.explanation}}</p>
                    </div>
                `).join('');
            }} else {{
                document.getElementById('wrongQuestions').style.display = 'none';
            }}
            
            // 隱藏導航按鈕，顯示結果
            document.getElementById('navButtons').style.display = 'none';
            document.getElementById('resultContainer').classList.add('show');
            
            // 滾動到結果
            document.getElementById('resultContainer').scrollIntoView({{ behavior: 'smooth' }});
        }}
        
        // 下載錯題
        function downloadWrongQuestions() {{
            const wrongList = questions.filter((q, idx) => answers[idx] !== q.correct);
            
            let content = `# 錯題整理 - {exam.title}\\n\\n`;
            content += `日期：${{new Date().toLocaleDateString()}}\\n`;
            content += `得分：${{Math.round((questions.length - wrongList.length) / questions.length * 100)}}%\\n\\n`;
            content += `---\\n\\n`;
            
            wrongList.forEach((q, idx) => {{
                const qIdx = questions.indexOf(q);
                content += `## 第 ${{qIdx + 1}} 題\\n\\n`;
                content += `**題目：** ${{q.question}}\\n\\n`;
                content += `- A. ${{q.options.A}}\\n`;
                content += `- B. ${{q.options.B}}\\n`;
                content += `- C. ${{q.options.C}}\\n`;
                content += `- D. ${{q.options.D}}\\n\\n`;
                content += `**您的答案：** ${{answers[qIdx] || '未作答'}}\\n`;
                content += `**正確答案：** ${{q.correct}}\\n\\n`;
                content += `**解析：** ${{q.explanation}}\\n\\n`;
                content += `---\\n\\n`;
            }});
            
            const blob = new Blob([content], {{ type: 'text/markdown;charset=utf-8' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `錯題整理_{exam.title.replace(' ', '_')}.md`;
            a.click();
            URL.revokeObjectURL(url);
        }}
        
        // 初始化
        init();
    </script>
</body>
</html>'''
    
    return html_content
