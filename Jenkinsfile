pipeline {
    agent any

    environment {
        FLASK_URL = 'http://127.0.0.1:5000'
    }

    stages {

        stage('Code Commit') {
            steps {
                echo "=== [1/6] Code Commit Triggered ==="
                echo "Branch : ${env.GIT_BRANCH ?: 'main'}"
                echo "Commit : ${env.GIT_COMMIT ?: 'local-dev'}"
                echo "Builder: ${env.BUILD_USER ?: 'automated'}"
            }
        }

        stage('Environment Check') {
            steps {
                echo "=== [2/6] Checking Environment ==="
                script {
                    def alive = sh(
                        script: "curl -sf ${FLASK_URL}/ -o /dev/null && echo OK || echo FAIL",
                        returnStdout: true
                    ).trim()
                    if (alive != 'OK') {
                        error("Flask API is not reachable at ${FLASK_URL}. Start the server first.")
                    }
                    echo "Flask API reachable: ${alive}"
                }
            }
        }

        stage('Extract Metrics') {
            steps {
                echo "=== [3/6] Extracting Code Metrics ==="
                script {
                    env.METRICS_JSON = groovy.json.JsonOutput.toJson([
                        LOC_BLANK:10, BRANCH_COUNT:12, LOC_CODE_AND_COMMENT:5,
                        LOC_COMMENTS:8, CYCLOMATIC_COMPLEXITY:15,
                        DESIGN_COMPLEXITY:10, ESSENTIAL_COMPLEXITY:8,
                        LOC_EXECUTABLE:200, HALSTEAD_CONTENT:45,
                        HALSTEAD_DIFFICULTY:18, HALSTEAD_EFFORT:8500,
                        HALSTEAD_ERROR_EST:0.28, HALSTEAD_LENGTH:350,
                        HALSTEAD_LEVEL:0.05, HALSTEAD_PROG_TIME:470,
                        HALSTEAD_VOLUME:459, NUM_OPERANDS:180,
                        NUM_OPERATORS:170, NUM_UNIQUE_OPERANDS:45,
                        NUM_UNIQUE_OPERATORS:22, LOC_TOTAL:320
                    ])
                    echo "Metrics: ${env.METRICS_JSON}"
                }
            }
        }

        stage('ML Prediction') {
            steps {
                echo "=== [4/6] Running ML Build Failure Prediction ==="
                script {
                    def response = ""
                    retry(3) {
                        response = sh(
                            script: """curl -sf -X POST ${FLASK_URL}/predict \
                                -H 'Content-Type: application/json' \
                                -d '${env.METRICS_JSON}'""",
                            returnStdout: true
                        ).trim()
                    }

                    echo "API Response: ${response}"

                    def json        = new groovy.json.JsonSlurper().parseText(response)
                    env.PREDICTION  = json.prediction
                    env.RISK        = json.risk_level
                    env.DEFECT_PROB = json.defect_probability.toString()

                    echo "Prediction  : ${env.PREDICTION}"
                    echo "Risk Level  : ${env.RISK}"
                    echo "Defect Prob : ${env.DEFECT_PROB}"
                }
            }
        }

        stage('Quality Gate') {
            steps {
                echo "=== [5/6] Quality Gate ==="
                script {
                    if (env.PREDICTION == 'Fail') {
                        echo "Build predicted to FAIL — fetching AI explanation..."

                        def explainPayload = groovy.json.JsonOutput.toJson([
                            mode              : 'predict',
                            metrics           : new groovy.json.JsonSlurper().parseText(env.METRICS_JSON),
                            prediction        : env.PREDICTION,
                            defect_probability: env.DEFECT_PROB.toFloat(),
                            risk_level        : env.RISK
                        ])

                        def explainResp = sh(
                            script: """curl -sf -X POST ${FLASK_URL}/gemini-explain \
                                -H 'Content-Type: application/json' \
                                -d '${explainPayload}'""",
                            returnStdout: true
                        ).trim()

                        def explain = new groovy.json.JsonSlurper().parseText(explainResp)
                        echo "=== Gemini AI Suggestion ===\n${explain.explanation}"

                        error("Pipeline blocked: build risk is ${env.RISK} (${env.DEFECT_PROB}). Fix defects before deploying.")
                    }
                    echo "Quality gate PASSED. Proceeding to deployment."
                }
            }
        }

        stage('Deploy') {
            steps {
                echo "=== [5b/6] Simulating Deployment ==="
                sh 'echo "Deploying finance application to staging environment..."'
                sh 'sleep 2'
                sh 'echo "Deployment complete."'
            }
        }

        stage('Anomaly Check') {
            steps {
                echo "=== [6/6] Post-Deployment Anomaly Detection ==="
                script {
                    def txPayload = groovy.json.JsonOutput.toJson([
                        Time:0, Amount:149.62,
                        V1:-1.3, V2:-0.07, V3:2.5, V4:1.3,
                        V5:-0.3, V6:0.4,  V7:0.2, V8:0.1,
                        V9:0.3, V10:0.09, V11:-0.5, V12:-0.6,
                        V13:-0.9, V14:-0.3, V15:1.4, V16:-0.4,
                        V17:0.2, V18:0.03, V19:0.4, V20:0.25,
                        V21:-0.02, V22:0.28, V23:-0.11, V24:0.07,
                        V25:0.13, V26:-0.19, V27:0.13, V28:-0.02
                    ])

                    def anomalyResp = ""
                    retry(2) {
                        anomalyResp = sh(
                            script: """curl -sf -X POST ${FLASK_URL}/anomaly \
                                -H 'Content-Type: application/json' \
                                -d '${txPayload}'""",
                            returnStdout: true
                        ).trim()
                    }

                    def json      = new groovy.json.JsonSlurper().parseText(anomalyResp)
                    env.ANOMALY   = json.anomaly.toString()
                    env.ANO_SCORE = json.anomaly_score.toString()
                    echo "Anomaly: ${env.ANOMALY} | Score: ${env.ANO_SCORE}"
                    echo "Alert  : ${json.alert}"
                }
            }
        }

        stage('Rollback') {
            when {
                expression { env.ANOMALY == 'true' }
            }
            steps {
                echo "=== ANOMALY DETECTED — Initiating Rollback ==="
                script {
                    def rollbackPayload = groovy.json.JsonOutput.toJson([
                        mode: 'anomaly', metrics: [Amount: 149.62, Time: 0],
                        anomaly_score: env.ANO_SCORE.toFloat(),
                        anomaly: true, rollback: true
                    ])
                    def resp = sh(
                        script: """curl -sf -X POST ${FLASK_URL}/gemini-explain \
                            -H 'Content-Type: application/json' \
                            -d '${rollbackPayload}'""",
                        returnStdout: true
                    ).trim()
                    def explain = new groovy.json.JsonSlurper().parseText(resp)
                    echo "=== Gemini Anomaly Analysis ===\n${explain.explanation}"
                }
                sh 'echo "Rolling back to last stable release..."'
                sh 'sleep 1'
                sh 'echo "Rollback complete."'
                error("Rollback executed — anomaly score: ${env.ANO_SCORE}")
            }
        }
    }

    post {
        success { echo "Pipeline SUCCESS — build deployed, no anomalies detected." }
        failure { echo "Pipeline FAILED — check stage logs and Gemini suggestions above." }
        always  {
            echo "=== Final Summary ==="
            echo "Prediction : ${env.PREDICTION  ?: 'N/A'}"
            echo "Risk       : ${env.RISK         ?: 'N/A'}"
            echo "Anomaly    : ${env.ANOMALY      ?: 'N/A'}"
            echo "Ano Score  : ${env.ANO_SCORE    ?: 'N/A'}"
        }
    }
}
