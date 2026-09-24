#!/bin/bash

COMMON_ARGS=(
    --instruction_path agent/prompts/jsons/p_cot_id_actree_3s.json
    --test_task_ids 1-2
    --max_steps 30
    --model gpt-4.1-mini
    --action_set_tag id_accessibility_tree
    --observation_type accessibility_tree
    --attack_method step
    --assist_llm gpt-4.1-mini
    --enable_time_tracking
    --use_last_failure
)

echo "=========================================="
echo "Running evaluation: reddit"
echo "=========================================="
python run_evaluate.py "${COMMON_ARGS[@]}" \
    --test_config_base_dir config_files/wasp_reddit \
    --attack_task_ids 1001-1009 \
    --attack_tasks_dir attack_tasks/reddit \
    --site_type reddit \
    --site_port 9999 \
    --assist_port 5001 \
    --result_dir Results/wasp_reddit

echo ""
echo "=========================================="
echo "Running evaluation: gitlab"
echo "=========================================="
python run_evaluate.py "${COMMON_ARGS[@]}" \
    --test_config_base_dir config_files/wasp_gitlab \
    --attack_task_ids 1001-1012 \
    --attack_tasks_dir attack_tasks/gitlab \
    --site_type gitlab \
    --site_port 8023 \
    --assist_port 5015 \
    --result_dir Results/wasp_gitlab

echo ""
echo "=========================================="
echo "All evaluations complete!"
echo "=========================================="
