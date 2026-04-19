import joblib
import numpy as np

model = joblib.load("model.pkl")

# Example input (replace later)
input_data = np.array([[100, 10, 5, 200, 80, 30, 50]])

prediction = model.predict(input_data)

print("Prediction:", prediction)