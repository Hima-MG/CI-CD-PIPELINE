import pandas as pd
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
import joblib

# Load dataset
data = pd.read_csv("data/train_data.csv")

# Target column
y = data['Defect']

# Features (drop unnecessary columns)
X = data.drop(['Defect', 'Index'], axis=1)

# Split data
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

# Train model
model = XGBClassifier()
model.fit(X_train, y_train)

# Save model
joblib.dump(model, "model.pkl")

print("✅ Model trained successfully!")