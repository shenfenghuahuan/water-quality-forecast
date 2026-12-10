/**
 * 智能诊断页面 JavaScript
 */

// 全局变量
let radarChart = null;

// 示例数据
const exampleData = {
    good: {
        temperature: 22.5,
        ph: 7.2,
        dissolved_oxygen: 8.5,
        conductivity: 350,
        turbidity: 10,
        permanganate_index: 2.5,
        ammonia: 0.15,
        total_phosphorus: 0.05,
        total_nitrogen: 0.5
    },
    moderate: {
        temperature: 25.0,
        ph: 7.8,
        dissolved_oxygen: 5.5,
        conductivity: 800,
        turbidity: 45,
        permanganate_index: 5.0,
        ammonia: 0.8,
        total_phosphorus: 0.15,
        total_nitrogen: 1.2
    },
    poor: {
        temperature: 28.0,
        ph: 8.5,
        dissolved_oxygen: 2.5,
        conductivity: 1500,
        turbidity: 120,
        permanganate_index: 12.0,
        ammonia: 2.5,
        total_phosphorus: 0.4,
        total_nitrogen: 3.0
    }
};

// 页面初始化
$(document).ready(function() {
    initRadarChart();
    bindEvents();
});

/**
 * 初始化雷达图
 */
function initRadarChart() {
    radarChart = echarts.init(document.getElementById('radarChart'), 'dark-tech');
    
    window.addEventListener('resize', function() {
        radarChart && radarChart.resize();
    });
}

/**
 * 绑定事件
 */
function bindEvents() {
    // 表单提交
    $('#diagnosisForm').submit(function(e) {
        e.preventDefault();
        submitDiagnosis();
    });
    
    // 重置按钮
    $('#resetBtn').click(function() {
        $('#diagnosisForm')[0].reset();
        resetResult();
    });
    
    // 示例数据填充
    $('[data-example]').click(function() {
        const type = $(this).data('example');
        fillExampleData(type);
    });
}

/**
 * 填充示例数据
 */
function fillExampleData(type) {
    const data = exampleData[type];
    if (!data) return;
    
    Object.keys(data).forEach(key => {
        $(`input[name="${key}"]`).val(data[key]);
    });
}

/**
 * 提交诊断请求
 */
function submitDiagnosis() {
    showLoading();
    
    // 收集表单数据
    const formData = {};
    $('#diagnosisForm').serializeArray().forEach(item => {
        formData[item.name] = parseFloat(item.value);
    });
    
    // 发送请求
    $.ajax({
        url: '/api/diagnosis/classify',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify(formData),
        success: function(res) {
            hideLoading();
            if (res.success) {
                displayResult(res);
            } else {
                showError(res.message);
            }
        },
        error: function(xhr) {
            hideLoading();
            showError('诊断请求失败，请检查输入参数');
        }
    });
}

/**
 * 显示诊断结果
 */
function displayResult(res) {
    // 获取水质等级对应的样式类
    const classMap = {
        'Ⅰ': 'class-1',
        'Ⅱ': 'class-2',
        'Ⅲ': 'class-3',
        'Ⅳ': 'class-4',
        'Ⅴ': 'class-5',
        '劣Ⅴ': 'class-bad'
    };
    
    const qualityClass = res.water_quality_class;
    const styleClass = classMap[qualityClass] || 'class-3';
    const confidence = (res.confidence * 100).toFixed(1);
    
    // 更新结果面板
    $('#resultPanel').html(`
        <div class="mb-3">
            <i class="bi bi-patch-check-fill text-success" style="font-size: 2rem;"></i>
        </div>
        <h5 class="text-secondary mb-2">诊断结果</h5>
        <div class="result-class ${styleClass}">${qualityClass}类水</div>
        <p class="text-secondary mt-2">置信度</p>
        <div class="confidence-bar">
            <div class="confidence-fill" style="width: ${confidence}%;"></div>
        </div>
        <p class="mt-2"><span class="text-accent fw-bold">${confidence}%</span></p>
    `);
    
    // 显示概率分布
    displayProbabilities(res.probabilities);
    
    // 显示雷达图
    displayRadarChart(res.radar_data);
}

/**
 * 显示概率分布
 */
function displayProbabilities(probs) {
    $('#probCard').show();
    
    const classes = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', '劣Ⅴ'];
    const colors = ['#198754', '#20c997', '#ffc107', '#fd7e14', '#dc3545', '#b02a37'];
    
    let html = '';
    classes.forEach((cls, i) => {
        const prob = probs[cls] || 0;
        const percent = (prob * 100).toFixed(1);
        html += `
            <div class="prob-item">
                <span class="prob-label">${cls}类</span>
                <div class="prob-bar">
                    <div class="prob-fill" style="width: ${percent}%; background: ${colors[i]};"></div>
                </div>
                <span class="prob-value">${percent}%</span>
            </div>
        `;
    });
    
    $('#probContainer').html(html);
}

/**
 * 显示雷达图
 */
function displayRadarChart(radarData) {
    $('#radarCard').show();
    
    const option = {
        tooltip: {},
        radar: {
            indicator: radarData.indicators,
            shape: 'polygon',
            splitNumber: 5,
            axisName: {
                color: '#495057'
            },
            splitLine: {
                lineStyle: {
                    color: '#dee2e6'
                }
            },
            splitArea: {
                areaStyle: {
                    color: ['rgba(13, 110, 253, 0.02)', 'rgba(13, 110, 253, 0.05)']
                }
            },
            axisLine: {
                lineStyle: {
                    color: '#adb5bd'
                }
            }
        },
        series: [{
            type: 'radar',
            data: [{
                value: radarData.values,
                name: '水质特征',
                symbol: 'circle',
                symbolSize: 6,
                lineStyle: {
                    color: '#0d6efd',
                    width: 2
                },
                areaStyle: {
                    color: 'rgba(13, 110, 253, 0.2)'
                },
                itemStyle: {
                    color: '#0d6efd'
                }
            }]
        }]
    };
    
    radarChart.setOption(option);
    radarChart.resize();
}

/**
 * 重置结果显示
 */
function resetResult() {
    $('#resultPanel').html(`
        <div class="text-muted mb-3">
            <i class="bi bi-arrow-left-circle" style="font-size: 3rem;"></i>
        </div>
        <p class="text-secondary">请在左侧输入水质参数后点击"智能诊断"</p>
    `);
    
    $('#probCard').hide();
    $('#radarCard').hide();
}

/**
 * 显示错误信息
 */
function showError(message) {
    $('#resultPanel').html(`
        <div class="text-danger mb-3">
            <i class="bi bi-exclamation-circle" style="font-size: 3rem;"></i>
        </div>
        <p class="text-danger">${message}</p>
    `);
}
