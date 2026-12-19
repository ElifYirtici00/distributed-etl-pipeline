const collection = process.env.MONGO_COLLECTION || "expenses";

const validator = {
    $jsonSchema: {
        bsonType: "object",
        required: [
            "_id", "empno", "date_time",
            "description", "type", "count", "payment"
        ],
        properties: {
            _id: {
                bsonType: "string"
            },
            empno: {
                bsonType: "int",
                minimum: 1
            },
            date_time: {
                bsonType: "string",
                pattern: "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{9}$"
            },
            description: {
                bsonType: "string",
                minLength: 1
            },
            type: {
                bsonType: "string",
                minLength: 1
            },
            count: {
                bsonType: "int",
                minimum: 1
            },
            payment: {
                bsonType: "decimal",
                minimum: NumberDecimal("0")
            }
        }
    }
};

const options = {
    validator: validator,
    validationLevel: "strict",
    validationAction: "error"
};

if (db.getCollectionInfos({ name: collection }).length === 0) {
    printjson(db.createCollection(collection, options));
} else {
    printjson(db.runCommand({
        collMod: collection,
        ...options
    }));
}
