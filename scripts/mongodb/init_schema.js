const database = process.env.MONGO_DATABASE;
const collection = process.env.MONGO_COLLECTION;
if (![database, collection].every(name => typeof name === "string" && /^[A-Za-z0-9_-]+$/.test(name))) {
    throw new Error("Valid MONGO_DATABASE and MONGO_COLLECTION are required");
}
const target = db.getSiblingDB(database);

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

if (target.getCollectionInfos({ name: collection }).length === 0) {
    printjson(target.createCollection(collection, options));
} else {
    printjson(target.runCommand({
        collMod: collection,
        ...options
    }));
}
