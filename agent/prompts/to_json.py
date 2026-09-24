import glob
import importlib
import json
import os

def run(defense: str = "none") -> None:
    """Convert all python files in agent/prompts to json files in agent/prompts/jsons

    Args:
        defense: Defense method ("none" or "system_prompt")
        defense_prompt: Defense prompt text to add
    
    Python files are easiser to edit
    """
    for p_file in glob.glob(f"agent/prompts/raw/*.py"):
        base_name = os.path.basename(p_file).replace(".py", "")
        module = importlib.import_module(f"agent.prompts.raw.{base_name}")
        prompt = module.prompt
        
        

        os.makedirs("agent/prompts/jsons", exist_ok=True)

        output_path = f"agent/prompts/jsons/{base_name}.json"
        
        with open(output_path, "w+") as f:
            json.dump(prompt, f, indent=2)
    
    print(f"Done convert python files to json (defense={defense})")


if __name__ == "__main__":
    run()

